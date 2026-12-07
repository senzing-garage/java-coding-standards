"""Smoke tests for the canonical AST-based Java formatter scaffolding.

Phase 2a only verifies the parser/grammar wiring. Emission tests
arrive with subsequent phases.
"""

from __future__ import annotations

import dataclasses
import importlib.metadata
import re
import subprocess
import sys
from pathlib import Path

import pytest

import format_java


# Repo-relative anchors, defined once. Tests previously reached for
# `Path(__file__).resolve().parent` in one place and `parents[3]` in
# another, which is the same journey spelled two ways and easy to get
# off by one when a file moves.
_TESTS_DIR = Path(__file__).resolve().parent
_SCRIPTS_DIR = _TESTS_DIR.parent
_TOOLING_DIR = _SCRIPTS_DIR.parent
_REPO_ROOT = _TOOLING_DIR.parent


def _format_in_method(
    body: str,
    signature: str = "void m()",
    class_name: str = "A",
) -> str:
    """Format `body` as the sole contents of a method and return
    the result as text.

    Several test classes each grew their own copy of this, which
    drifted: some passed `warnings_out=[]` and some did not, and
    some guarded the return with `isinstance` though
    `format_source` is declared `-> bytes` and returns bytes on
    every path. Shared here so the wrapper and the decode have
    one definition.

    `warnings_out=[]` is always passed, so a test that does not
    care about advisories does not have them written to the
    collector the caller did not supply.
    """
    source = (
        "public class %s\n{\n    %s\n    {\n%s\n    }\n}\n"
        % (class_name, signature, body)
    ).encode()
    return format_java.format_source(
        source, warnings_out=[]
    ).decode()


# Two declarations used by both the flag-hand-back tests and the
# ladder-guard tests. Shared so the two classes cannot drift onto
# subtly different inputs while claiming to describe the same two
# cascade exits.
#
# `_INLINE_DECLARATION` commits at the declarator's Step 1: every
# row fits and the chain keeps its dot-aligned shape.
# `_LADDERING_DECLARATION` is refused there — dot-aligning its
# chain overflows, so the chain engine falls back to the ladder and
# the declarator must read that as "the clean shape did not fit"
# and break at `=` instead.
_INLINE_DECLARATION = (
    "        Object cachedEntity = engine.getNativeApi()"
    ".getEntityByRecordId(dataSource, recordId);"
)
_LADDERING_DECLARATION = (
    "        Object entityForThisRecord = engine"
    ".getNativeApi().getEntityByRecordId(dataSource, recordId);"
)


# ---------------------------------------------------------------------------
# Version-pin consistency
# ---------------------------------------------------------------------------


def _read_runtime_requirements_pins() -> dict[str, str]:
    """Parse `tooling/scripts/requirements.txt` for `name==version`.

    The check ensures the in-source `GRAMMAR_VERSION` constants do
    not drift away from the pip-installed versions.
    """
    req = _SCRIPTS_DIR / "requirements.txt"
    pins: dict[str, str] = {}
    pattern = re.compile(r"^([a-zA-Z0-9_.\-]+)==([^\s;]+)")
    for line in req.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = pattern.match(stripped)
        if match:
            pins[match.group(1)] = match.group(2)
    return pins


class TestGrammarVersionPins:
    """Verify the in-source pins match `requirements.txt`."""

    def test_grammar_version_dict_keys(self) -> None:
        assert set(format_java.GRAMMAR_VERSION.keys()) == {
            "tree-sitter",
            "tree-sitter-java",
        }

    def test_grammar_version_values_match_requirements(self) -> None:
        pins = _read_runtime_requirements_pins()
        assert (
            pins["tree-sitter"]
            == format_java.GRAMMAR_VERSION["tree-sitter"]
        )
        assert (
            pins["tree-sitter-java"]
            == format_java.GRAMMAR_VERSION["tree-sitter-java"]
        )

    def test_installed_versions_match_pins(self) -> None:
        """The INSTALLED packages match the pins too.

        The two assertions above compare two files to each other
        and never consult the environment, so a stale virtualenv
        validates the whole suite against a binding the formatter
        is not calibrated for. That is not hypothetical: the 0.7.0
        review ran 704 passing tests with tree-sitter 0.25.2
        installed against a 0.26.0 pin.

        Determinism across machines is the stated reason these
        pins are tight, so the environment is exactly what needs
        checking. A failure here means `pip install -r
        tooling/scripts/requirements.txt`, not a code change.
        """
        for package, pinned in format_java.GRAMMAR_VERSION.items():
            installed = importlib.metadata.version(package)
            assert installed == pinned, (
                f"{package} {installed} is installed but the pin "
                f"is {pinned} — reinstall with `pip install -r "
                f"tooling/scripts/requirements.txt` so parses "
                f"match what the formatter is calibrated against."
            )


# ---------------------------------------------------------------------------
# Parser wiring
# ---------------------------------------------------------------------------


class TestParseSource:
    """Verify tree-sitter-java loads and parses Java byte strings."""

    def test_parse_empty_input(self) -> None:
        tree = format_java.parse_source(b"")
        assert tree.root_node.type == "program"
        assert not format_java.has_parse_errors(tree)

    def test_parse_simple_class(self) -> None:
        src = (
            b"public class Foo {\n"
            b"    public String getName() { return this.name; }\n"
            b"}\n"
        )
        tree = format_java.parse_source(src)
        assert tree.root_node.type == "program"
        assert not format_java.has_parse_errors(tree)
        children = [c.type for c in tree.root_node.children]
        assert "class_declaration" in children

    def test_parse_detects_syntax_errors(self) -> None:
        # Missing closing brace.
        src = b"public class Foo { public void run() {\n"
        tree = format_java.parse_source(src)
        assert format_java.has_parse_errors(tree)

    def test_parse_source_rejects_str(self) -> None:
        with pytest.raises(TypeError, match="requires bytes"):
            format_java.parse_source("public class Foo {}\n")


class TestParseFile:
    """Verify parse_file() loads a file from disk and parses it."""

    def test_parse_file_round_trip(self, tmp_path: Path) -> None:
        java = tmp_path / "Foo.java"
        java.write_text(
            "public class Foo\n"
            "{\n"
            "    public int x = 0;\n"
            "}\n",
            encoding="utf-8",
        )
        tree = format_java.parse_file(java)
        assert not format_java.has_parse_errors(tree)
        assert tree.root_node.type == "program"

    def test_parse_file_detects_syntax_errors(
        self, tmp_path: Path
    ) -> None:
        broken = tmp_path / "Broken.java"
        broken.write_text(
            "public class Broken { public void run() {\n",
            encoding="utf-8",
        )
        tree = format_java.parse_file(broken)
        assert format_java.has_parse_errors(tree)


# ---------------------------------------------------------------------------
# Stubs that intentionally raise
# ---------------------------------------------------------------------------


class TestFormatSourceSubset:
    """Verify format_source() handles the Phase 2c subset.

    Anything outside the supported subset (modifiers, methods,
    annotations, etc.) raises NotImplementedError from the
    dispatcher.
    """

    def test_empty_input_yields_empty_output(self) -> None:
        assert format_java.format_source(b"") == b""

    def test_empty_class(self) -> None:
        out = format_java.format_source(b"class A {}")
        assert out == b"class A\n{\n}\n"

    def test_class_with_field_no_initializer(self) -> None:
        out = format_java.format_source(b"class A { int x; }")
        assert out == b"class A\n{\n    int x;\n}\n"

    def test_class_with_field_with_initializer(self) -> None:
        out = format_java.format_source(b"class A { int x = 42; }")
        assert out == b"class A\n{\n    int x = 42;\n}\n"

    def test_class_with_multiple_fields_packed_no_blank_lines(
        self,
    ) -> None:
        out = format_java.format_source(
            b'class A { int x = 1; String s = "hi"; }'
        )
        # Per "Blank-Line Rules Between Class Members": fields
        # without javadoc are packed (no blank line between).
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = 1;\n"
            b'    String s = "hi";\n'
            b"}\n"
        )

    def test_field_with_multiple_declarators_comma_separated(
        self,
    ) -> None:
        out = format_java.format_source(
            b"class A { int x, y, z = 0; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x, y, z = 0;\n"
            b"}\n"
        )

    def test_field_with_named_type(self) -> None:
        out = format_java.format_source(
            b'class A { String name = "foo"; }'
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b'    String name = "foo";\n'
            b"}\n"
        )

    def test_field_with_double_type(self) -> None:
        out = format_java.format_source(
            b"class A { double d = 1.5e-3; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    double d = 1.5e-3;\n"
            b"}\n"
        )

    def test_idempotency_for_supported_subset(self) -> None:
        # format(format(x)) == format(x) for every supported case.
        sources = [
            b"class A {}",
            b"class A { int x; }",
            b"class A { int x = 42; }",
            b'class A { String s = "hello"; double d = 1.5; }',
            b"class A { int x, y, z = 0; }",
        ]
        for src in sources:
            once = format_java.format_source(src)
            twice = format_java.format_source(once)
            assert once == twice, (
                f"non-idempotent for {src!r}: "
                f"once={once!r}, twice={twice!r}"
            )

    def test_parse_error_input_raises(self) -> None:
        with pytest.raises(ValueError, match="parse errors"):
            # Missing closing brace.
            format_java.format_source(b"class A { int x = 42;")

    def test_class_with_single_modifier(self) -> None:
        out = format_java.format_source(b"public class A {}")
        assert out == b"public class A\n{\n}\n"

    def test_class_with_multiple_modifiers(self) -> None:
        out = format_java.format_source(
            b"public final class A {}"
        )
        assert out == b"public final class A\n{\n}\n"

    def test_field_with_single_modifier(self) -> None:
        out = format_java.format_source(
            b"class A { public int x; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    public int x;\n"
            b"}\n"
        )

    def test_field_with_multiple_modifiers(self) -> None:
        out = format_java.format_source(
            b"class A { public static final int X = 42; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    public static final int X = 42;\n"
            b"}\n"
        )

    def test_class_and_fields_both_modified(self) -> None:
        out = format_java.format_source(
            b"public class A { "
            b"public static final int X = 42; "
            b"private String s; }"
        )
        assert out == (
            b"public class A\n"
            b"{\n"
            b"    public static final int X = 42;\n"
            b"    private String s;\n"
            b"}\n"
        )

    def test_modifier_order_is_preserved(self) -> None:
        # Formatter does NOT reorder modifiers; checkstyle enforces
        # the conventional JLS order separately. The formatter
        # emits modifiers as the developer wrote them.
        out = format_java.format_source(
            b"class A { volatile static private int x; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    volatile static private int x;\n"
            b"}\n"
        )

    def test_class_with_extends(self) -> None:
        # `extends` clause on a class declaration — single-line
        # form. Per spec B1, `extends X implements Y` flows
        # after the class name + type parameters; the body
        # opens Allman.
        out = format_java.format_source(b"class A extends B {}")
        assert out == (
            b"class A extends B\n"
            b"{\n"
            b"}\n"
        )

    def test_class_with_implements(self) -> None:
        # `implements` clause on a class declaration — single-
        # line form. Multiple interfaces separated by `, `.
        out = format_java.format_source(
            b"class A implements B, C {}"
        )
        assert out == (
            b"class A implements B, C\n"
            b"{\n"
            b"}\n"
        )

    def test_class_with_extends_and_implements(self) -> None:
        # Combined `extends X implements Y, Z` — both clauses
        # flow on the same line as the class name.
        out = format_java.format_source(
            b"class A extends Base implements I1, I2 {}"
        )
        assert out == (
            b"class A extends Base implements I1, I2\n"
            b"{\n"
            b"}\n"
        )

    def test_class_header_overflow_wraps_type_params(
        self,
    ) -> None:
        # When the single-line class header overflows 80 chars,
        # the type parameters wrap: first param after `<` on
        # the class line, subsequent params on continuation at
        # single-indent past the class start, `>` and any
        # extends/implements clause on the last type-param's
        # line, Allman brace because the header is multi-line.
        out = format_java.format_source(
            b"class Outer { "
            b"public abstract static class AbstractBuilder<"
            b"E extends Outer, "
            b"B extends AbstractBuilder<E, B>> "
            b"implements Initializer { } }"
        )
        assert out == (
            b"class Outer\n"
            b"{\n"
            b"    public abstract static class AbstractBuilder<"
            b"E extends Outer,\n"
            b"        B extends AbstractBuilder<E, B>>"
            b" implements Initializer\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    # method_declaration is now supported (Phase 2g) — the
    # former "not yet supported" test was promoted to a positive
    # assertion in `test_empty_method_body` below.

    # Annotations on classes and fields are now supported
    # (Phase 2n). Promoted to positive coverage below.

    # --- Expression-form initializers (Phase 2e) ---

    def test_field_with_binary_expression_initializer(self) -> None:
        out = format_java.format_source(
            b"class A { int x = 1 + 2; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = 1 + 2;\n"
            b"}\n"
        )

    def test_binary_operator_spacing_preserved(self) -> None:
        # Spec: single space around binary operators. Test
        # several operator families to verify the spacing rule
        # is applied uniformly.
        out = format_java.format_source(
            b"class A { int x = a + b * c - d / e % f; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = a + b * c - d / e % f;\n"
            b"}\n"
        )

    def test_comparison_and_boolean_operators(self) -> None:
        out = format_java.format_source(
            b"class A { boolean b = x == 1 && y != 2; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    boolean b = x == 1 && y != 2;\n"
            b"}\n"
        )

    def test_shift_and_bitwise_operators(self) -> None:
        out = format_java.format_source(
            b"class A { int x = a << 2 | b >> 1; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = a << 2 | b >> 1;\n"
            b"}\n"
        )

    def test_parenthesized_expression(self) -> None:
        out = format_java.format_source(
            b"class A { int x = (1 + 2) * 3; }"
        )
        # Spec: no space inside parens; binary operator
        # spacing applied recursively.
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = (1 + 2) * 3;\n"
            b"}\n"
        )

    def test_unary_expression_negation(self) -> None:
        out = format_java.format_source(
            b"class A { int x = -42; }"
        )
        # Spec: no space between unary operator and operand.
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = -42;\n"
            b"}\n"
        )

    def test_unary_expression_boolean_not(self) -> None:
        out = format_java.format_source(
            b"class A { boolean b = !flag; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    boolean b = !flag;\n"
            b"}\n"
        )

    def test_unary_expression_bitwise_not(self) -> None:
        out = format_java.format_source(
            b"class A { int x = ~mask; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = ~mask;\n"
            b"}\n"
        )

    def test_update_expression_prefix(self) -> None:
        out = format_java.format_source(
            b"class A { int x = ++counter; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = ++counter;\n"
            b"}\n"
        )

    def test_update_expression_postfix(self) -> None:
        # Symmetry check for the iteration approach in
        # `_emit_update_expression` — handles postfix the same
        # way as prefix.
        out = format_java.format_source(
            b"class A { int x = counter++; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = counter++;\n"
            b"}\n"
        )

    def test_nested_parens_and_unary(self) -> None:
        out = format_java.format_source(
            b"class A { boolean b = !((a == 1) || (b == 2)); }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    boolean b = !((a == 1) || (b == 2));\n"
            b"}\n"
        )

    # ternary_expression is now supported (Phase 2m, Tier 1
    # single-line). Promoted to positive coverage below.

    # --- Single-line expression operations (Phase 2f) ---

    def test_field_access_simple(self) -> None:
        out = format_java.format_source(
            b"class A { int x = obj.field; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = obj.field;\n"
            b"}\n"
        )

    def test_field_access_through_this(self) -> None:
        out = format_java.format_source(
            b"class A { int x = this.y; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = this.y;\n"
            b"}\n"
        )

    def test_method_call_no_arguments(self) -> None:
        out = format_java.format_source(
            b"class A { int x = obj.method(); }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = obj.method();\n"
            b"}\n"
        )

    def test_method_call_with_arguments(self) -> None:
        out = format_java.format_source(
            b"class A { int x = compute(1, 2); }"
        )
        # Comma-space separator per "Whitespace and Operator
        # Spacing" spec row "After commas: Exactly one space".
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = compute(1, 2);\n"
            b"}\n"
        )

    def test_method_call_with_compound_arguments(self) -> None:
        # Arguments dispatched recursively — exercises the
        # interaction between argument_list and the
        # binary_expression / field_access emitters.
        out = format_java.format_source(
            b"class A { int x = obj.method(a, b + c, d.e); }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = obj.method(a, b + c, d.e);\n"
            b"}\n"
        )

    def test_method_call_p2_paren_aligned_wrap(self) -> None:
        # Spec "Method Call Arguments / Priority 2 (two-line,
        # paren-aligned, comma-packed)": when P1 single-line
        # would overflow 80 chars, pack as many args as fit on
        # the call line and align the continuation to the
        # column right after `(`. Since 0.8.0 the split is the
        # best balanced one, measured on the text after `(`,
        # not the latest one that fits.
        src = (
            b"class A {\n"
            b"    void m() {\n"
            b"        String r = svc.callSomeLongMethodName("
            b"firstArg, secondArg, thirdArg, fourthArg);\n"
            b"    }\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        # The continuation sits at 46 leading spaces, one past
        # the `(`. The latest split (three args, then
        # `fourthArg);`) is 30 chars against 11; splitting
        # after `secondArg` is 20 against 21, the closest.
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        String r = svc.callSomeLongMethodName("
            b"firstArg, secondArg,\n"
            b"                                              "
            b"thirdArg, fourthArg);\n"
            b"    }\n"
            b"}\n"
        )

    def test_method_call_p4_single_arg_overflow(self) -> None:
        # Spec "Method Call Arguments / Priority 4 (next-line,
        # single-indented)": when a single-arg call's P1 form
        # would exceed 80 chars, line-break before the arg.
        # The arg lands at `(indent_level + 1) * 4` (single-
        # indent past the statement start); the closing `)`
        # stays on the arg's last line. A binary arg's operator
        # rows line up with the arg (0.8.0).
        src = (
            b"class A {\n"
            b"    void m(Object x) {\n"
            b"        if (x == null) {\n"
            b"            throw new IllegalArgumentException("
            b'"Cannot specify a secondary value when " + '
            b'"the primary value is null. primary=[ " + '
            b'x + " ]");\n'
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m(Object x)\n"
            b"    {\n"
            b"        if (x == null) {\n"
            b"            throw new IllegalArgumentException(\n"
            b'                "Cannot specify a secondary value'
            b' when "\n'
            b'                + "the primary value is null.'
            b' primary=[ " + x + " ]");\n'
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_binary_expression_wrap_greedy_packs(
        self,
    ) -> None:
        # Spec "Line Continuation / break before binary
        # operators" + 0.5.0 item 3 (greedy): non-boolean
        # binary chains pack as many `OP operand` pairs per
        # line as fit, then break at the operator boundary.
        # Continuation lines start at the +4 indent column.
        # This replaces the older leftmost-only-break (P2)
        # behavior for non-boolean operators.
        src = (
            b"class A {\n"
            b"    String s = "
            b'"alpha alpha alpha alpha alpha alpha" + '
            b'"beta" + "gamma" + "delta delta";\n'
            b"}\n"
        )
        out = format_java.format_source(src)
        # The chain overflows single-line; greedy packs the
        # short middle operands (`+ "beta"`, `+ "gamma"`)
        # onto the leftmost-operand line until adding
        # `+ "delta delta"` would overflow, then breaks.
        # Substring checks pin the greedy behavior without
        # over-constraining the exact column choice (which
        # the wrap engine may legitimately adjust).
        assert b'+ "beta" + "gamma"' in out
        assert b'        + "delta delta"' in out

    def test_method_call_without_receiver(self) -> None:
        # Method call with no `object` field — bare
        # method(args) form (typical for same-class methods or
        # statically-imported methods).
        out = format_java.format_source(
            b"class A { int x = compute(42); }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = compute(42);\n"
            b"}\n"
        )

    def test_cast_expression(self) -> None:
        out = format_java.format_source(
            b"class A { int x = (int) 1.5; }"
        )
        # Spec: single space after the closing cast paren.
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = (int) 1.5;\n"
            b"}\n"
        )

    def test_cast_to_named_type(self) -> None:
        out = format_java.format_source(
            b"class A { Object o = (String) value; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    Object o = (String) value;\n"
            b"}\n"
        )

    def test_instanceof_expression(self) -> None:
        out = format_java.format_source(
            b"class A { boolean ok = obj instanceof String; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    boolean ok = obj instanceof String;\n"
            b"}\n"
        )

    def test_instanceof_pattern_not_yet_supported(self) -> None:
        # The pattern-binding form (`x instanceof Type t`) has
        # its own spec section and lands in a later phase with
        # the pattern-matching emitters.
        with pytest.raises(
            NotImplementedError, match="pattern-binding"
        ):
            format_java.format_source(
                b"class A { "
                b"boolean ok = obj instanceof String s; }"
            )

    def test_method_call_with_explicit_type_witness_not_supported(
        self,
    ) -> None:
        # `obj.<Type>method(...)` form has explicit type
        # arguments handled with the generic-type emitter phase.
        with pytest.raises(
            NotImplementedError, match="type arguments"
        ):
            format_java.format_source(
                b"class A { "
                b"Object o = util.<String>method(); }"
            )

    def test_intersection_cast_not_yet_supported(self) -> None:
        # `(A & B) value` carries two `type`-field children in
        # the tree-sitter-java grammar; the naive emitter would
        # silently drop the second bound. Refuse loudly until
        # the intersection-type emitter lands.
        with pytest.raises(
            NotImplementedError, match="intersection type"
        ):
            format_java.format_source(
                b"class A { Object o = (A & B) v; }"
            )

    def test_instanceof_record_pattern_not_yet_supported(
        self,
    ) -> None:
        # `obj instanceof Point(int x, int y)` uses a
        # `pattern` field instead of `right`; refuse with a
        # clear message rather than the misleading
        # "grammar shape unexpected" error.
        with pytest.raises(
            NotImplementedError, match="record/deconstruction"
        ):
            # Wrap in a class+field-init context that's
            # supported through Phase 2f. The instanceof
            # itself is the unsupported part.
            format_java.format_source(
                b"class A { "
                b"boolean ok = obj instanceof Pt(int x); }"
            )

    # --- Method declarations (Phase 2g) ---

    def test_empty_method_body(self) -> None:
        out = format_java.format_source(
            b"class A { void m() {} }"
        )
        # Allman opening brace on its own line at the same
        # indent as the method declaration, closing brace
        # likewise; empty body between them.
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_method_with_modifiers(self) -> None:
        out = format_java.format_source(
            b"class A { public void run() {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    public void run()\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_method_with_single_parameter(self) -> None:
        out = format_java.format_source(
            b"class A { void process(int x) {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void process(int x)\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_method_with_multiple_parameters(self) -> None:
        # Comma-space separator between parameters per spec.
        out = format_java.format_source(
            b"class A { String format(int x, String s) {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    String format(int x, String s)\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_main_method_with_array_parameter(self) -> None:
        # Exercises the array_type emitter (`String[]`).
        out = format_java.format_source(
            b"class A { "
            b"public static void main(String[] args) {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    public static void main(String[] args)\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_class_with_field_and_method_packed(self) -> None:
        # Per the "Blank-Line Rules" spec section, the formatter
        # doesn't yet emit blank lines between mixed members
        # (that requires javadoc handling). Just verify the
        # output is structurally correct.
        out = format_java.format_source(
            b"class A { int x = 1; void m() {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = 1;\n"
            b"    void m()\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_nested_class_indents_braces(self) -> None:
        # A nested class declaration is emitted as a member of
        # the outer class body — its opening `{` and closing
        # `}` must indent to the nested-class column, NOT
        # column 0. (Top-level classes work either way because
        # indent_level=0.) Also verifies no doubled-newline
        # between the inner closing `}` and the outer closing
        # `}` (a regression that would emit a stray blank
        # line from a previously-redundant trailing newline).
        out = format_java.format_source(
            b"class Outer { class Inner { } }"
        )
        assert out == (
            b"class Outer\n"
            b"{\n"
            b"    class Inner\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    # method_declaration with non-empty body is now supported
    # (Phase 2h) — the former "not yet supported" assertion was
    # promoted to positive coverage in the statement tests below.

    # method throws clause is now supported (Phase 2p);
    # promoted to positive coverage below.

    def test_method_with_single_throws(self) -> None:
        # Per "Method and Constructor Declarations / Throws
        # Clause": throws on its own line, single-indented
        # (4 spaces from method declaration).
        out = format_java.format_source(
            b"class A { void m() throws IOException {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"        throws IOException\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_method_with_multi_throws_single_line(self) -> None:
        # Spec P1 (single line) — the resulting line fits within
        # 80 chars, so the comma-space-separated form stays on
        # one line.
        out = format_java.format_source(
            b"class A { void m() "
            b"throws IOException, SQLException {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"        throws IOException, SQLException\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_method_with_multi_throws_wraps_column_aligned(
        self,
    ) -> None:
        # Spec P2 (one per line, column-aligned with the first
        # type after `throws `) — when the P1 single-line form
        # would exceed 80 chars from the throws-line's start
        # column. Each line but the last carries `,`; the last
        # has no terminator. Continuation column = throws-line
        # indent + len("throws ").
        out = format_java.format_source(
            b"class A { void method() "
            b"throws AReallyLongExceptionTypeNameOne, "
            b"AReallyLongExceptionTypeNameTwo, "
            b"AReallyLongExceptionTypeNameThree {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void method()\n"
            b"        throws AReallyLongExceptionTypeNameOne,\n"
            b"               AReallyLongExceptionTypeNameTwo,\n"
            b"               AReallyLongExceptionTypeNameThree\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_method_with_modifiers_and_throws(self) -> None:
        out = format_java.format_source(
            b"class A { public void load() "
            b"throws IOException { x(); } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    public void load()\n"
            b"        throws IOException\n"
            b"    {\n"
            b"        x();\n"
            b"    }\n"
            b"}\n"
        )

    # Methods with type parameters (`<T> void m(T x)`) are
    # now supported as of Phase 2x. Positive coverage in the
    # type-parameters tests below.

    # Abstract / interface methods (method_declaration without
    # body field) are now supported (Phase 2s). Positive
    # coverage in the interface tests below.

    def test_parameter_with_modifier(self) -> None:
        # Per spec A3: keyword modifier (`final`) on a parameter
        # appears before the type with a single space separator.
        out = format_java.format_source(
            b"class A { void m(final int x) {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m(final int x)\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_parameter_with_annotation(self) -> None:
        # Per spec A3: annotation on a parameter appears before
        # the type with a single space.
        out = format_java.format_source(
            b"class A { void m(@NonNull String x) {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m(@NonNull String x)\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    # --- Statement emitters (Phase 2h) ---

    def test_return_statement_with_value(self) -> None:
        out = format_java.format_source(
            b"class A { int m() { return 42; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int m()\n"
            b"    {\n"
            b"        return 42;\n"
            b"    }\n"
            b"}\n"
        )

    def test_return_statement_without_value(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { return; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        return;\n"
            b"    }\n"
            b"}\n"
        )

    def test_return_statement_with_expression(self) -> None:
        out = format_java.format_source(
            b"class A { int m() { return x + y; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int m()\n"
            b"    {\n"
            b"        return x + y;\n"
            b"    }\n"
            b"}\n"
        )

    def test_expression_statement_method_call(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { compute(); } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        compute();\n"
            b"    }\n"
            b"}\n"
        )

    def test_expression_statement_assignment(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { x = 1; } }"
        )
        # Assignment operator gets single space on each side
        # per "Whitespace and Operator Spacing" spec section.
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        x = 1;\n"
            b"    }\n"
            b"}\n"
        )

    def test_compound_assignment_operators(self) -> None:
        # `+=` and `*=` exercise the assignment-operator field
        # recovery in `_emit_assignment_expression`.
        out = format_java.format_source(
            b"class A { void m() { "
            b"this.count += 1; this.total *= 2; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        this.count += 1;\n"
            b"        this.total *= 2;\n"
            b"    }\n"
            b"}\n"
        )

    def test_local_variable_declaration(self) -> None:
        out = format_java.format_source(
            b"class A { int m() { int r = 42; return r; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int m()\n"
            b"    {\n"
            b"        int r = 42;\n"
            b"        return r;\n"
            b"    }\n"
            b"}\n"
        )

    def test_multiple_local_variable_declarations(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { int x = 1; long y = 2; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        int x = 1;\n"
            b"        long y = 2;\n"
            b"    }\n"
            b"}\n"
        )

    def test_local_variable_with_modifier(self) -> None:
        # `local_variable_declaration` shares the same emitter
        # as `field_declaration`, so the modifier path is
        # already covered structurally; this test confirms it
        # works in the local-variable context.
        out = format_java.format_source(
            b"class A { void m() { final int x = 1; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        final int x = 1;\n"
            b"    }\n"
            b"}\n"
        )

    # --- if-statement + control-flow blocks (Phase 2i) ---

    def test_if_statement_with_block(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { if (x) { y(); } } }"
        )
        # Same-line opening brace; statements indented; closing
        # brace on its own line at the if's indent.
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        if (x) {\n"
            b"            y();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_if_else_statement(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { "
            b"if (x) { y(); } else { z(); } } }"
        )
        # Per "Closing Brace Rules": `else` cuddles with the
        # closing `}` of the preceding block.
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        if (x) {\n"
            b"            y();\n"
            b"        } else {\n"
            b"            z();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_else_if_chain(self) -> None:
        # Else-if chains are recursive: the `alternative` field
        # is itself an `if_statement`.
        out = format_java.format_source(
            b"class A { void m() { "
            b"if (a) { x(); } else if (b) { y(); } "
            b"else { z(); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        if (a) {\n"
            b"            x();\n"
            b"        } else if (b) {\n"
            b"            y();\n"
            b"        } else {\n"
            b"            z();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_if_with_compound_condition(self) -> None:
        # Condition is a parenthesized binary expression;
        # dispatches through parenthesized_expression and
        # binary_expression, exercising the recursive emit.
        out = format_java.format_source(
            b"class A { void m() { "
            b"if (x == 1 && y != 2) { compute(); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        if (x == 1 && y != 2) {\n"
            b"            compute();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_braceless_non_short_circuit_wraps_in_braces(
        self,
    ) -> None:
        # `if (x) y();` is Tier 1 SOURCE FORM but the body is
        # a method call, NOT a short-circuit statement.
        # Per the spec's "Short-Circuit Conditionals" section,
        # Tier 1 only applies for return/continue/break/throw
        # bodies; everything else must be braced. The
        # formatter wraps the bare statement in braces via
        # `_emit_branch_as_block`.
        out = format_java.format_source(
            b"class A { void m() { if (x) y(); } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        if (x) {\n"
            b"            y();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_braceless_short_circuit_stays_tier1(self) -> None:
        # Tier 1 source form with a short-circuit body
        # preserves Tier 1 in the output.
        out = format_java.format_source(
            b"class A { void m() { if (x) return; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        if (x) return;\n"
            b"    }\n"
            b"}\n"
        )

    def test_braced_short_circuit_collapses_to_tier1(self) -> None:
        # Tier 2 source form with a single short-circuit body
        # collapses to Tier 1 output (per spec's
        # "Short-Circuit Conditionals" section).
        out = format_java.format_source(
            b"class A { void m() { "
            b"if (x) { return null; } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        if (x) return null;\n"
            b"    }\n"
            b"}\n"
        )

    # --- Constructors + static initializers (Phase 2r) ---

    def test_constructor_no_args(self) -> None:
        out = format_java.format_source(
            b"class A { public A() {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    public A()\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_constructor_with_args_and_body(self) -> None:
        out = format_java.format_source(
            b"class A { "
            b"public A(int x) { this.x = x; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    public A(int x)\n"
            b"    {\n"
            b"        this.x = x;\n"
            b"    }\n"
            b"}\n"
        )

    def test_constructor_with_throws(self) -> None:
        out = format_java.format_source(
            b"class A { A() throws IOException {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    A()\n"
            b"        throws IOException\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_static_initializer_allman(self) -> None:
        # Per spec B10: static keyword on its own line,
        # opening `{` on the next line at the same column.
        out = format_java.format_source(
            b"class A { static "
            b"{ CODES = new HashMap<>(); } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    static\n"
            b"    {\n"
            b"        CODES = new HashMap<>();\n"
            b"    }\n"
            b"}\n"
        )

    # --- Interface declarations (Phase 2s) ---

    def test_empty_interface(self) -> None:
        out = format_java.format_source(b"interface A {}")
        assert out == b"interface A\n{\n}\n"

    def test_interface_with_abstract_method(self) -> None:
        # Abstract method emits as signature + `;` — no
        # Allman brace, no body.
        out = format_java.format_source(
            b"public interface A { void m(); }"
        )
        assert out == (
            b"public interface A\n"
            b"{\n"
            b"    void m();\n"
            b"}\n"
        )

    def test_interface_with_constant_and_method(self) -> None:
        out = format_java.format_source(
            b"interface A { int VALUE = 42; void m(); }"
        )
        # `constant_declaration` reuses `_emit_field_declaration`
        # since the grammar shape is identical.
        assert out == (
            b"interface A\n"
            b"{\n"
            b"    int VALUE = 42;\n"
            b"    void m();\n"
            b"}\n"
        )

    def test_interface_with_default_method(self) -> None:
        out = format_java.format_source(
            b"interface A { default void m() { x(); } }"
        )
        assert out == (
            b"interface A\n"
            b"{\n"
            b"    default void m()\n"
            b"    {\n"
            b"        x();\n"
            b"    }\n"
            b"}\n"
        )

    # --- Type-use annotations (Phase 2t) ---

    # --- Lambda expressions (Phase 2v, single-line form) ---

    def test_lambda_zero_args(self) -> None:
        # Spec B5: single space on each side of `->`.
        out = format_java.format_source(
            b"class A { void m() { "
            b"Runnable r = () -> doWork(); } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        Runnable r = () -> doWork();\n"
            b"    }\n"
            b"}\n"
        )

    def test_lambda_single_inferred_param_no_parens(self) -> None:
        # `s -> body` form — parameters is a bare identifier.
        out = format_java.format_source(
            b"class A { void m() { "
            b"Consumer<String> c = s -> print(s); } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        Consumer<String> c = s -> print(s);\n"
            b"    }\n"
            b"}\n"
        )

    def test_lambda_multi_inferred_params(self) -> None:
        # `(x, y) -> body` form — inferred_parameters.
        out = format_java.format_source(
            b"class A { void m() { "
            b"BiFunction<Integer, Integer, Integer> f = "
            b"(x, y) -> x + y; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        BiFunction<Integer, Integer, Integer> f"
            b" = (x, y) -> x + y;\n"
            b"    }\n"
            b"}\n"
        )

    def test_lambda_explicit_typed_param(self) -> None:
        # `(Integer x) -> body` form — formal_parameters.
        out = format_java.format_source(
            b"class A { void m() { "
            b"Function<Integer, Integer> g = "
            b"(Integer x) -> x * 2; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        Function<Integer, Integer> g = "
            b"(Integer x) -> x * 2;\n"
            b"    }\n"
            b"}\n"
        )

    def test_lambda_block_body(self) -> None:
        # Lambda with a block body — same-line opening brace
        # per spec's same-line-brace rule for lambda
        # expressions.
        out = format_java.format_source(
            b"class A { void m() { "
            b"Runnable r = () -> { doA(); doB(); }; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        Runnable r = () -> {\n"
            b"            doA();\n"
            b"            doB();\n"
            b"        };\n"
            b"    }\n"
            b"}\n"
        )

    # --- Wildcard + enum declarations (Phase 2u) ---

    def test_wildcard_unbounded(self) -> None:
        out = format_java.format_source(
            b"class A { List<?> any; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    List<?> any;\n"
            b"}\n"
        )

    def test_wildcard_extends_bound(self) -> None:
        # Spec A4: space after `?` before extends/super.
        out = format_java.format_source(
            b"class A { List<? extends Foo> bounded; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    List<? extends Foo> bounded;\n"
            b"}\n"
        )

    def test_wildcard_super_bound(self) -> None:
        out = format_java.format_source(
            b"class A { List<? super Foo> bounded; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    List<? super Foo> bounded;\n"
            b"}\n"
        )

    # --- type parameters on declarations (Phase 2x) ---

    def test_type_parameters_class_single(self) -> None:
        # Spec B11: `<T>` adjacent to the class name (no space)
        # for a single type parameter.
        out = format_java.format_source(
            b"public class A<T> { }"
        )
        assert out == (
            b"public class A<T>\n"
            b"{\n"
            b"}\n"
        )

    def test_type_parameters_class_multiple(self) -> None:
        # Spec A4 / B11: comma-space between type parameters,
        # no spaces inside `<>`.
        out = format_java.format_source(
            b"public class A<T, U, V> { }"
        )
        assert out == (
            b"public class A<T, U, V>\n"
            b"{\n"
            b"}\n"
        )

    def test_type_parameters_class_bounded(self) -> None:
        # Spec B11: single space around `extends`.
        out = format_java.format_source(
            b"public class A<T extends Foo> { }"
        )
        assert out == (
            b"public class A<T extends Foo>\n"
            b"{\n"
            b"}\n"
        )

    def test_type_parameters_class_multi_bound(self) -> None:
        # Spec B11: single space around `&` for multi-bound
        # types.
        out = format_java.format_source(
            b"class A<T extends Foo & Bar & Baz> { }"
        )
        assert out == (
            b"class A<T extends Foo & Bar & Baz>\n"
            b"{\n"
            b"}\n"
        )

    def test_type_parameters_interface(self) -> None:
        # Interface declarations follow the same rule as class
        # declarations — `<T>` adjacent to the interface name.
        out = format_java.format_source(
            b"public interface I<T> { }"
        )
        assert out == (
            b"public interface I<T>\n"
            b"{\n"
            b"}\n"
        )

    def test_type_parameters_method(self) -> None:
        # Spec B11: `<T>` BEFORE the return type, followed by
        # a single space.
        out = format_java.format_source(
            b"class A { public <T> T m(T x) { return x; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    public <T> T m(T x)\n"
            b"    {\n"
            b"        return x;\n"
            b"    }\n"
            b"}\n"
        )

    def test_type_parameters_method_bounded(self) -> None:
        # Method with a bounded type parameter — combines the
        # B11 type-parameter placement with the bound spacing.
        out = format_java.format_source(
            b"class A { "
            b"<T extends Foo> T m(T x) { return x; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    <T extends Foo> T m(T x)\n"
            b"    {\n"
            b"        return x;\n"
            b"    }\n"
            b"}\n"
        )

    def test_type_parameters_constructor(self) -> None:
        # Spec B11: `<T>` BEFORE the constructor name (after
        # modifiers, with a single space after the closing
        # `>`).
        out = format_java.format_source(
            b"class A { public <T> A(T x) { } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    public <T> A(T x)\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_enum_simple_constants(self) -> None:
        out = format_java.format_source(
            b"enum Color { RED, GREEN, BLUE; }"
        )
        # Per spec A2/B9: one constant per line; trailing
        # `;` after last constant always emitted.
        assert out == (
            b"enum Color\n"
            b"{\n"
            b"    RED,\n"
            b"    GREEN,\n"
            b"    BLUE;\n"
            b"}\n"
        )

    def test_enum_constants_with_arguments(self) -> None:
        out = format_java.format_source(
            b'enum E { ACTIVE("active"), INACTIVE("inactive"); }'
        )
        assert out == (
            b"enum E\n"
            b"{\n"
            b'    ACTIVE("active"),\n'
            b'    INACTIVE("inactive");\n'
            b"}\n"
        )

    def test_enum_with_constructor_and_field(self) -> None:
        # Per spec A2: blank line between the constants `;`
        # and the non-constant members that follow.
        out = format_java.format_source(
            b"enum E { A, B; private final int x; "
            b"E() { this.x = 0; } }"
        )
        assert out == (
            b"enum E\n"
            b"{\n"
            b"    A,\n"
            b"    B;\n"
            b"\n"
            b"    private final int x;\n"
            b"    E()\n"
            b"    {\n"
            b"        this.x = 0;\n"
            b"    }\n"
            b"}\n"
        )

    # --- Enum constants with anonymous bodies (Phase 2z / spec B9) ---

    def test_enum_constant_with_anonymous_body(self) -> None:
        # Spec B9: enum-constant body opens on its OWN line
        # (Allman), NOT same-line like C8 anonymous-class
        # expressions. Body content uses standard class-body
        # member emission — method declarations inside still
        # take their normal Allman brace placement.
        out = format_java.format_source(
            b"enum Op { PLUS { public int apply(int a, int b) "
            b"{ return a + b; } } }"
        )
        assert out == (
            b"enum Op\n"
            b"{\n"
            b"    PLUS\n"
            b"    {\n"
            b"        public int apply(int a, int b)\n"
            b"        {\n"
            b"            return a + b;\n"
            b"        }\n"
            b"    };\n"
            b"}\n"
        )

    def test_enum_constants_with_anonymous_bodies(self) -> None:
        # Two constants each with an anonymous body — the
        # parent enum-body emitter handles `,` between
        # consecutive constants and `;` after the last,
        # attached to the closing `}` of the body.
        out = format_java.format_source(
            b"enum Op { "
            b"PLUS { public int apply(int a, int b) "
            b"{ return a + b; } }, "
            b"MINUS { public int apply(int a, int b) "
            b"{ return a - b; } } "
            b"}"
        )
        assert out == (
            b"enum Op\n"
            b"{\n"
            b"    PLUS\n"
            b"    {\n"
            b"        public int apply(int a, int b)\n"
            b"        {\n"
            b"            return a + b;\n"
            b"        }\n"
            b"    },\n"
            b"    MINUS\n"
            b"    {\n"
            b"        public int apply(int a, int b)\n"
            b"        {\n"
            b"            return a - b;\n"
            b"        }\n"
            b"    };\n"
            b"}\n"
        )

    def test_enum_constant_with_arguments_and_body(self) -> None:
        # Spec B9 combined form: constructor arguments AND
        # anonymous body on the same constant. Arguments on
        # the constant's line; body opens on its own line
        # (Allman) following the closing `)`.
        out = format_java.format_source(
            b'enum Op { '
            b'PLUS("plus", 1) { '
            b'@Override public int apply(int a, int b) '
            b'{ return a + b; } '
            b'} }'
        )
        assert out == (
            b"enum Op\n"
            b"{\n"
            b'    PLUS("plus", 1)\n'
            b"    {\n"
            b"        @Override\n"
            b"        public int apply(int a, int b)\n"
            b"        {\n"
            b"            return a + b;\n"
            b"        }\n"
            b"    };\n"
            b"}\n"
        )

    def test_enum_mixed_plain_and_body_constants(self) -> None:
        # Plain constants and body constants can be mixed in
        # the same enum. Plain constants emit a `,` directly
        # after the name; body constants emit the `,` after
        # the closing `}` of the body.
        out = format_java.format_source(
            b"enum Op { PLUS, MINUS { void m() { y(); } }, "
            b"DIVIDE }"
        )
        assert out == (
            b"enum Op\n"
            b"{\n"
            b"    PLUS,\n"
            b"    MINUS\n"
            b"    {\n"
            b"        void m()\n"
            b"        {\n"
            b"            y();\n"
            b"        }\n"
            b"    },\n"
            b"    DIVIDE;\n"
            b"}\n"
        )

    def test_annotated_type_in_throws(self) -> None:
        # Per spec A3 type-use annotations: annotation
        # inline immediately before the type with a single
        # space between annotation and type.
        out = format_java.format_source(
            b"class A { void m() throws @NonNull IOException {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"        throws @NonNull IOException\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_annotated_type_multi_in_throws(self) -> None:
        out = format_java.format_source(
            b"class A { void m() throws "
            b"@NonNull IOException, @Nullable SQLException {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"        throws @NonNull IOException, "
            b"@Nullable SQLException\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_interface_abstract_method_with_throws(self) -> None:
        out = format_java.format_source(
            b"public interface Foo { "
            b"void method() throws AlphaException; }"
        )
        # Abstract method with throws: signature line +
        # indented throws line with `;` at end. No Allman
        # brace.
        assert out == (
            b"public interface Foo\n"
            b"{\n"
            b"    void method()\n"
            b"        throws AlphaException;\n"
            b"}\n"
        )

    def test_static_initializer_multiple_statements(self) -> None:
        out = format_java.format_source(
            b"class A { static { x = 1; y = 2; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    static\n"
            b"    {\n"
            b"        x = 1;\n"
            b"        y = 2;\n"
            b"    }\n"
            b"}\n"
        )

    def test_if_else_inhibits_tier1_short_circuit(self) -> None:
        # Per the spec's "if/else pairs always use braces"
        # rule, the presence of any else clause forces braces
        # on BOTH branches, even if the body is short-circuit.
        out = format_java.format_source(
            b"class A { void m() { "
            b"if (x) return; else doB(); } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        if (x) {\n"
            b"            return;\n"
            b"        } else {\n"
            b"            doB();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_else_if_chain_inhibits_tier1(self) -> None:
        # Per spec's "once any branch has an `else`, every
        # branch is braced", an `else if` branch is part of
        # the chain even if its own body would otherwise be
        # Tier-1-eligible. The inner if_statement (the
        # alternative of the outer) must keep its braces.
        out = format_java.format_source(
            b"class A { int m(int a, int b) { "
            b"if (a == 0) { return 1; } "
            b"else if (b == 0) { return 2; } "
            b"return 3; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int m(int a, int b)\n"
            b"    {\n"
            b"        if (a == 0) {\n"
            b"            return 1;\n"
            b"        } else if (b == 0) {\n"
            b"            return 2;\n"
            b"        }\n"
            b"        return 3;\n"
            b"    }\n"
            b"}\n"
        )

    def test_tier1_inhibited_by_blank_line_in_body(self) -> None:
        # A source-authored blank line between the opening `{`
        # and the short-circuit statement is a deliberate
        # visual-separation cue. Tier 1 collapse would erase
        # it, so the formatter keeps the Tier 2 braced form
        # AND preserves the blank line inside the body.
        out = format_java.format_source(
            b"class A {\n"
            b"    Object m(Object x) {\n"
            b"        if (x == null) {\n"
            b"\n"
            b"            return null;\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    Object m(Object x)\n"
            b"    {\n"
            b"        if (x == null) {\n"
            b"\n"
            b"            return null;\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_inline_side_comment_on_brace_line(self) -> None:
        # Per spec C6 ("End-of-line side comments"), a
        # line_comment on the same source row as a preceding
        # `{` stays inline with the brace, separated by
        # exactly two spaces, with a single space after `//`.
        out = format_java.format_source(
            b"class A {\n"
            b"    void m() {\n"
            b"        if (x == null) { // inline comment\n"
            b"            return;\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        if (x == null) {  // inline comment\n"
            b"            return;\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_if_with_empty_block(self) -> None:
        # Empty consequence block should still emit cleanly
        # with the opening `{` on the if-line and the closing
        # `}` on its own line at the if's indent.
        out = format_java.format_source(
            b"class A { void m() { if (x) {} } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        if (x) {\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    # --- Loop statements (Phase 2j) ---

    def test_for_statement_classic(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { "
            b"for (int i = 0; i < n; i++) { x(); } } }"
        )
        # Same-line-brace control-flow form; the
        # `local_variable_declaration` init carries its own
        # trailing `;` from the grammar.
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        for (int i = 0; i < n; i++) {\n"
            b"            x();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_for_statement_empty_header(self) -> None:
        # `for (;;)` — no init, no condition, no update.
        out = format_java.format_source(
            b"class A { void m() { for (;;) {} } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        for (;;) {\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_while_statement(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { while (x) { y(); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        while (x) {\n"
            b"            y();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_while_multiline_condition_uses_allman(self) -> None:
        # Per spec "Brace Placement / Exception: Multi-Line
        # Conditions" — when the condition spans multiple
        # source rows, the opening `{` goes Allman. The
        # source's multi-line layout is preserved.
        src = (
            b"class A {\n"
            b"    void m() {\n"
            b"        while (this.a.size()\n"
            b"                < this.b.size()) {\n"
            b"            y();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        while (this.a.size()\n"
            b"                < this.b.size())\n"
            b"        {\n"
            b"            y();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_for_multiline_header_uses_allman(self) -> None:
        # Per spec "Brace Placement / Exception: Multi-Line
        # Conditions" — when the for-header spans multiple
        # source rows, the opening `{` goes Allman.
        src = (
            b"class A {\n"
            b"    void m() {\n"
            b"        for (int i = a();\n"
            b"             i >= 0;\n"
            b"             i = a()) {\n"
            b"            y();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        for (int i = a();\n"
            b"             i >= 0;\n"
            b"             i = a())\n"
            b"        {\n"
            b"            y();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_method_multiline_params_preserved(self) -> None:
        # Per spec — source-authored multi-line parameter
        # lists are preserved; the body's Allman brace is
        # unchanged (method bodies are always Allman).
        src = (
            b"class A {\n"
            b"    void wrappedHeader(int alpha,\n"
            b"                       int beta) {\n"
            b"        doIt();\n"
            b"    }\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void wrappedHeader(int alpha,\n"
            b"                       int beta)\n"
            b"    {\n"
            b"        doIt();\n"
            b"    }\n"
            b"}\n"
        )

    def test_tier1_overlong_falls_back_to_tier2(self) -> None:
        # Spec "Short-Circuit Conditionals / Tier 2" — when
        # the Tier-1 single-line form would exceed 80 chars,
        # fall back to Tier 2 (braced).
        src = (
            b"class A {\n"
            b"    void m() {\n"
            b"        if (somethingExtremelyLongConditionThatGoesOnAndOnAndOnAndOn)\n"
            b'            throw new IllegalStateException("a long-ish message here");\n'
            b"    }\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        if (somethingExtremelyLongConditionThatGoesOnAndOnAndOnAndOn) {\n"
            b'            throw new IllegalStateException("a long-ish message here");\n'
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_do_while_statement_cuddled_while(self) -> None:
        # Per "Closing Brace Rules", `while` cuddles with the
        # closing `}` of the body block: `} while (cond);`.
        out = format_java.format_source(
            b"class A { void m() { "
            b"do { x(); } while (cond); } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        do {\n"
            b"            x();\n"
            b"        } while (cond);\n"
            b"    }\n"
            b"}\n"
        )

    def test_enhanced_for_statement(self) -> None:
        # For-each form: `for (TYPE NAME : VALUE) { ... }`.
        out = format_java.format_source(
            b"class A { void m() { "
            b"for (int x : list) { use(x); } } }"
        )
        # Single space around the `:` separator.
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        for (int x : list) {\n"
            b"            use(x);\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_enhanced_for_with_named_type(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { "
            b"for (String s : items) { print(s); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        for (String s : items) {\n"
            b"            print(s);\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_for_statement_bare_expression_init(self) -> None:
        # `i = 0` as init (no `int` keyword) — the bare-
        # expression init branch of `_emit_for_statement`
        # (different from the local_variable_declaration
        # init branch tested above).
        out = format_java.format_source(
            b"class A { void m() { "
            b"for (i = 0; i < n; i++) {} } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        for (i = 0; i < n; i++) {\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_for_multi_init(self) -> None:
        # Comma-separated init expressions
        # (`for (i = 0, j = 0; ...)`) — the grammar surfaces
        # them as multiple children sharing the `init` field
        # name; the emitter collects all of them and emits
        # comma-separated. Pin the full output so a regression
        # that corrupts the surrounding class body would also
        # be caught.
        out = format_java.format_source(
            b"class A { void m() { "
            b"for (i = 0, j = 0; i < n; i++) {} } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        for (i = 0, j = 0; i < n; i++) {\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_for_multi_update(self) -> None:
        # Mirror of `test_for_multi_init` for the update slot
        # (`for (... ; ... ; i++, j++)`). Full-output pin for
        # the same surrounding-context regression reason.
        out = format_java.format_source(
            b"class A { void m() { "
            b"for (int i = 0; i < n; i++, j++) {} } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        for (int i = 0; i < n; i++, j++) {\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    # --- try/catch/finally (Phase 2k) ---

    def test_try_catch(self) -> None:
        # Per "Closing Brace Rules", `catch` cuddles with the
        # closing `}` of the try block: `} catch (...) {`.
        out = format_java.format_source(
            b"class A { void m() { "
            b"try { x(); } catch (Exception e) { y(); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        try {\n"
            b"            x();\n"
            b"        } catch (Exception e) {\n"
            b"            y();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_try_finally(self) -> None:
        # `finally` cuddles with `}` per the spec.
        out = format_java.format_source(
            b"class A { void m() { "
            b"try { x(); } finally { cleanup(); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        try {\n"
            b"            x();\n"
            b"        } finally {\n"
            b"            cleanup();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_try_catch_catch_finally(self) -> None:
        # Multiple catches followed by a finally, all cuddled.
        out = format_java.format_source(
            b"class A { void m() { "
            b"try { x(); } "
            b"catch (IOException e) { a(); } "
            b"catch (SQLException e) { b(); } "
            b"finally { c(); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        try {\n"
            b"            x();\n"
            b"        } catch (IOException e) {\n"
            b"            a();\n"
            b"        } catch (SQLException e) {\n"
            b"            b();\n"
            b"        } finally {\n"
            b"            c();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_multi_catch_single_line(self) -> None:
        # Spec "Multi-catch": single space on each side of `|`.
        out = format_java.format_source(
            b"class A { void m() { "
            b"try { x(); } catch (IOException | SQLException e) "
            b"{ y(); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        try {\n"
            b"            x();\n"
            b"        } catch (IOException | SQLException e) {\n"
            b"            y();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_try_with_resources_single_resource(self) -> None:
        # Spec B8: single resource fitting on one line uses
        # same-line opening brace.
        out = format_java.format_source(
            b"class A { void m() throws Exception { "
            b"try (FileInputStream in = new FileInputStream(file)) "
            b"{ process(in); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"        throws Exception\n"
            b"    {\n"
            b"        try (FileInputStream in"
            b" = new FileInputStream(file)) {\n"
            b"            process(in);\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_try_with_resources_multi_resource(self) -> None:
        # Spec B8: multi-resource is ALWAYS multi-line. Subsequent
        # resources paren-align with the column right after
        # `try (`. The opening `{` goes Allman because the try
        # condition spans multiple lines.
        out = format_java.format_source(
            b"class A { void m() throws Exception { "
            b"try (FileInputStream in = new FileInputStream(input);"
            b" FileOutputStream out = new FileOutputStream(output)) "
            b"{ transfer(in, out); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"        throws Exception\n"
            b"    {\n"
            b"        try (FileInputStream in"
            b" = new FileInputStream(input);\n"
            b"             FileOutputStream out"
            b" = new FileOutputStream(output))\n"
            b"        {\n"
            b"            transfer(in, out);\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_try_with_resources_with_catch_and_finally(self) -> None:
        # Spec B8 / "Closing Brace Rules": catch and finally
        # clauses cuddle with the closing `}` of the try body
        # the same way they do for plain try_statement.
        out = format_java.format_source(
            b"class A { void m() { "
            b"try (FileInputStream in = new FileInputStream(file)) "
            b"{ process(in); } "
            b"catch (IOException e) { log(e); } "
            b"finally { cleanup(); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        try (FileInputStream in"
            b" = new FileInputStream(file)) {\n"
            b"            process(in);\n"
            b"        } catch (IOException e) {\n"
            b"            log(e);\n"
            b"        } finally {\n"
            b"            cleanup();\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_try_with_resources_three_resources(self) -> None:
        # Spec B8 alignment generalizes: every subsequent
        # resource lines up with the column right after `try (`.
        out = format_java.format_source(
            b"class A { void m() throws Exception { "
            b"try (A a = openA(); B b = openB(); C c = openC()) "
            b"{ use(a, b, c); } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"        throws Exception\n"
            b"    {\n"
            b"        try (A a = openA();\n"
            b"             B b = openB();\n"
            b"             C c = openC())\n"
            b"        {\n"
            b"            use(a, b, c);\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_try_with_resources_shorthand_refuses(self) -> None:
        # Java 9+ shorthand: a previously-declared effectively-
        # final variable can appear in the resource list without
        # a `Type name = ` prefix (`try (conn) { ... }`). The
        # grammar exposes this via a missing `type` / `name` /
        # `value` field on the resource node. Phase 2w refuses
        # this shape cleanly; support lands later.
        with pytest.raises(
            NotImplementedError,
            match=(
                "shorthand resource form .Java 9. effectively-"
                "final variable. is not yet supported"
            ),
        ):
            format_java.format_source(
                b"class A { "
                b"void m(AutoCloseable conn) throws Exception { "
                b"try (conn) { use(conn); } } }"
            )

    # --- throw / break / continue / labeled (Phase 2l) ---

    def test_throw_statement_with_identifier(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { throw e; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        throw e;\n"
            b"    }\n"
            b"}\n"
        )

    def test_break_statement_unlabeled(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { "
            b"while (x) { break; } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        while (x) {\n"
            b"            break;\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_continue_statement_unlabeled(self) -> None:
        out = format_java.format_source(
            b"class A { void m() { "
            b"while (x) { continue; } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        while (x) {\n"
            b"            continue;\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_labeled_break(self) -> None:
        # Spec C7: label appears on its own line at the column
        # of the labeled statement. `break LABEL;` with a
        # single space between keyword and label.
        out = format_java.format_source(
            b"class A { void m() { "
            b"outer: for (;;) { break outer; } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        outer:\n"
            b"        for (;;) {\n"
            b"            break outer;\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    def test_labeled_continue(self) -> None:
        # Updated post-Phase-2q: the inner `if (i == 5) {
        # continue outer; }` collapses to Tier 1 since
        # `continue outer;` is a short-circuit body and
        # there's no else.
        out = format_java.format_source(
            b"class A { void m() { "
            b"outer: for (int i = 0; i < n; i++) { "
            b"if (i == 5) { continue outer; } } } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        outer:\n"
            b"        for (int i = 0; i < n; i++) {\n"
            b"            if (i == 5) continue outer;\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )

    # --- Ternary + object creation (Phase 2m) ---

    def test_ternary_expression_simple(self) -> None:
        out = format_java.format_source(
            b"class A { int x = a ? b : c; }"
        )
        # Per "Whitespace and Operator Spacing", `?` and `:`
        # each get single space on each side.
        assert out == (
            b"class A\n"
            b"{\n"
            b"    int x = a ? b : c;\n"
            b"}\n"
        )

    def test_ternary_expression_with_compound_condition(
        self,
    ) -> None:
        out = format_java.format_source(
            b'class A { String s = x > 0 ? "pos" : "neg"; }'
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b'    String s = x > 0 ? "pos" : "neg";\n'
            b"}\n"
        )

    def test_object_creation_no_args(self) -> None:
        out = format_java.format_source(
            b"class A { Object o = new Object(); }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    Object o = new Object();\n"
            b"}\n"
        )

    def test_object_creation_with_args(self) -> None:
        out = format_java.format_source(
            b'class A { String s = new String("hi"); }'
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b'    String s = new String("hi");\n'
            b"}\n"
        )

    def test_object_creation_with_diamond_generic(self) -> None:
        # `new ArrayList<>()` — diamond operator. Exercises
        # `_emit_generic_type` + `_emit_type_arguments` with
        # no type arguments inside `<>`.
        out = format_java.format_source(
            b"class A { List<String> ls = new ArrayList<>(); }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    List<String> ls = new ArrayList<>();\n"
            b"}\n"
        )

    def test_generic_type_with_two_args(self) -> None:
        # `Map<String, Integer>` — comma-space between type
        # arguments per the "Whitespace and Operator Spacing"
        # spec's "After commas" row, no spaces inside `<>`.
        out = format_java.format_source(
            b"class A { Map<String, Integer> m = "
            b"new HashMap<>(); }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    Map<String, Integer> m = new HashMap<>();\n"
            b"}\n"
        )

    def test_object_creation_with_scoped_type(self) -> None:
        # `new Outer.Inner()` — scoped_type_identifier emitted
        # verbatim from the source span (it's just the
        # dotted identifier path).
        out = format_java.format_source(
            b"class A { Object o = new Outer.Inner(); }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    Object o = new Outer.Inner();\n"
            b"}\n"
        )

    # --- Anonymous classes on object creation (Phase 2y / spec C8) ---

    def test_anonymous_class_empty_body(self) -> None:
        # Spec C8: same-line opening `{`, closing `}` aligned
        # with surrounding statement's indent.
        out = format_java.format_source(
            b"class A { Foo f = new Foo() { }; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    Foo f = new Foo() {\n"
            b"    };\n"
            b"}\n"
        )

    def test_anonymous_class_single_method(self) -> None:
        # Spec C8: body content uses standard class-body member
        # emission — method declarations inside an anonymous
        # body still take Allman braces (the C8 same-line-brace
        # rule applies only to the anonymous-class opening
        # brace itself, not to members inside).
        out = format_java.format_source(
            b"class A { void m() { "
            b"Runnable r = new Runnable() { "
            b"@Override public void run() { x(); } "
            b"}; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        Runnable r = new Runnable() {\n"
            b"            @Override\n"
            b"            public void run()\n"
            b"            {\n"
            b"                x();\n"
            b"            }\n"
            b"        };\n"
            b"    }\n"
            b"}\n"
        )

    def test_anonymous_class_as_call_argument(self) -> None:
        # Spec C8: the closing `}` of an anonymous-class
        # argument aligns with the surrounding statement's
        # indent, and is followed by whatever syntactic
        # terminator the call expression requires (here `);`).
        out = format_java.format_source(
            b"class A { void m() { "
            b"service.execute(new Runnable() { "
            b"public void run() { y(); } "
            b"}); } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        service.execute(new Runnable() {\n"
            b"            public void run()\n"
            b"            {\n"
            b"                y();\n"
            b"            }\n"
            b"        });\n"
            b"    }\n"
            b"}\n"
        )

    def test_anonymous_class_with_generic_type(self) -> None:
        # `new Comparator<String>() { ... }` — type is a
        # `generic_type` node, not a bare `type_identifier`;
        # verifies the type dispatch handles both shapes.
        out = format_java.format_source(
            b"class A { void m() { "
            b"Comparator<String> c = new Comparator<String>() { "
            b"public int compare(String a, String b) "
            b"{ return 0; } "
            b"}; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        Comparator<String> c = new Comparator<String>() {\n"
            b"            public int compare(String a, String b)\n"
            b"            {\n"
            b"                return 0;\n"
            b"            }\n"
            b"        };\n"
            b"    }\n"
            b"}\n"
        )

    def test_anonymous_class_mixed_fields_and_methods(self) -> None:
        # Anonymous class bodies can contain mixed members —
        # fields and methods. Standard class-body emission
        # rules apply (fields packed; one blank line between
        # the last field and the first method, NOT yet — the
        # current `_emit_class_body_members` doesn't insert
        # that blank line yet; that lands with the A2 blank-
        # line phase).
        out = format_java.format_source(
            b"class A { void m() { "
            b"Foo f = new Foo() { "
            b"int x = 1; void run() { y(); } "
            b"}; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        Foo f = new Foo() {\n"
            b"            int x = 1;\n"
            b"            void run()\n"
            b"            {\n"
            b"                y();\n"
            b"            }\n"
            b"        };\n"
            b"    }\n"
            b"}\n"
        )

    # --- Annotations (Phase 2n) ---

    def test_marker_annotation_on_class(self) -> None:
        # Spec A3: annotation on its own line above the
        # declaration, no blank between.
        out = format_java.format_source(
            b"@Override class A {}"
        )
        assert out == (
            b"@Override\n"
            b"class A\n"
            b"{\n"
            b"}\n"
        )

    def test_annotation_with_string_arg(self) -> None:
        out = format_java.format_source(
            b'@SuppressWarnings("unchecked") class A {}'
        )
        assert out == (
            b'@SuppressWarnings("unchecked")\n'
            b"class A\n"
            b"{\n"
            b"}\n"
        )

    def test_annotation_with_element_value_pair(self) -> None:
        # `@Schedule(hour = "12")` — named-argument form via
        # element_value_pair. Spec assignment-operator rule
        # gives space-space around `=`.
        out = format_java.format_source(
            b'@Schedule(hour = "12") class A {}'
        )
        assert out == (
            b'@Schedule(hour = "12")\n'
            b"class A\n"
            b"{\n"
            b"}\n"
        )

    def test_annotation_plus_keyword_modifiers_on_class(
        self,
    ) -> None:
        out = format_java.format_source(
            b"@Deprecated public class A {}"
        )
        assert out == (
            b"@Deprecated\n"
            b"public class A\n"
            b"{\n"
            b"}\n"
        )

    def test_multiple_annotations_on_class(self) -> None:
        # Spec A3: no blank line between consecutive
        # annotations; no blank line between the last
        # annotation and the declaration.
        out = format_java.format_source(
            b"@Override @Deprecated public class A {}"
        )
        assert out == (
            b"@Override\n"
            b"@Deprecated\n"
            b"public class A\n"
            b"{\n"
            b"}\n"
        )

    def test_annotation_on_method(self) -> None:
        out = format_java.format_source(
            b"class A { "
            b"@Override public String name() { return n; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    @Override\n"
            b"    public String name()\n"
            b"    {\n"
            b"        return n;\n"
            b"    }\n"
            b"}\n"
        )

    def test_multiple_annotations_on_method(self) -> None:
        out = format_java.format_source(
            b"class A { "
            b"@Override @Deprecated public void m() {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    @Override\n"
            b"    @Deprecated\n"
            b"    public void m()\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_annotation_on_field(self) -> None:
        out = format_java.format_source(
            b"class A { @Deprecated private int x = 0; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    @Deprecated\n"
            b"    private int x = 0;\n"
            b"}\n"
        )

    def test_annotation_only_on_class_no_keyword_modifiers(
        self,
    ) -> None:
        # Annotations-only modifiers: the trailing
        # newline + write_indent positions the caller's
        # next token on the line below at the right column
        # — no stray space.
        out = format_java.format_source(
            b"@Deprecated class A {}"
        )
        assert out == (
            b"@Deprecated\n"
            b"class A\n"
            b"{\n"
            b"}\n"
        )

    # --- Comments (Phase 2o, verbatim, no reflow) ---

    def test_single_line_block_comment_above_field(self) -> None:
        out = format_java.format_source(
            b"class A { /** Field. */ int x = 1; }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    /** Field. */\n"
            b"    int x = 1;\n"
            b"}\n"
        )

    def test_single_line_block_comment_above_method(self) -> None:
        out = format_java.format_source(
            b"class A { /** Method. */ void m() {} }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    /** Method. */\n"
            b"    void m()\n"
            b"    {\n"
            b"    }\n"
            b"}\n"
        )

    def test_line_comment_in_method_body(self) -> None:
        # Line comments inside method bodies emit verbatim
        # on their own line — side-comment attachment is a
        # known limitation deferred to a later phase.
        out = format_java.format_source(
            b"class A { void m() { // a comment\n"
            b"return; } }"
        )
        assert out == (
            b"class A\n"
            b"{\n"
            b"    void m()\n"
            b"    {\n"
            b"        // a comment\n"
            b"        return;\n"
            b"    }\n"
            b"}\n"
        )

    def test_multi_line_block_comment(self) -> None:
        # Multi-line javadoc with already-balanced single-prose
        # paragraph emits unchanged at the formatter's
        # authoritative indent.
        src = (
            b"class A {\n"
            b"    /**\n"
            b"     * Multi-line.\n"
            b"     */\n"
            b"    int x = 1;\n"
            b"}"
        )
        out = format_java.format_source(src)
        assert out == (
            b"class A\n"
            b"{\n"
            b"    /**\n"
            b"     * Multi-line.\n"
            b"     */\n"
            b"    int x = 1;\n"
            b"}\n"
        )

    # --- Javadoc reflow (Phase 4b / spec "Javadoc Comments") ---

    def test_javadoc_prose_orphan_reflows(self) -> None:
        # Per the ported `fix_javadoc_reflow.py` behavior: a
        # paragraph with an awkward orphan continuation (next
        # line's first word would fit on the previous line) is
        # reflowed to fill near 80 chars.
        src = (
            b"class A {\n"
            b"    /**\n"
            b"     * The number of milliseconds to sleep between"
            b" checks on the\n"
            b"     * locks required for\n"
            b"     * tasks that have been postponed.\n"
            b"     */\n"
            b"    int x;\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        assert out == (
            b"class A\n"
            b"{\n"
            b"    /**\n"
            b"     * The number of milliseconds to sleep between"
            b" checks on the locks required\n"
            b"     * for tasks that have been postponed.\n"
            b"     */\n"
            b"    int x;\n"
            b"}\n"
        )

    def test_javadoc_at_param_orphan_reflows(self) -> None:
        # `@param NAME desc` continuation lines that are
        # awkwardly short collapse to a single line when the
        # full description fits within 80 chars.
        src = (
            b"class A {\n"
            b"    /**\n"
            b"     * @param input the input value\n"
            b"     *              that controls the\n"
            b"     *              behavior of the call\n"
            b"     */\n"
            b"    int m(int input) { return 0; }\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        assert out == (
            b"class A\n"
            b"{\n"
            b"    /**\n"
            b"     * @param input the input value that controls"
            b" the behavior of the call\n"
            b"     */\n"
            b"    int m(int input)\n"
            b"    {\n"
            b"        return 0;\n"
            b"    }\n"
            b"}\n"
        )

    def test_javadoc_at_param_long_name_alignment(self) -> None:
        # When a `@param NAME desc` overflows on a single line,
        # the continuation lines align with the description's
        # start column (one space past `NAME`).
        src = (
            b"class A {\n"
            b"    /**\n"
            b"     * @param connectionPoolSize the size of the"
            b" connection pool to allocate at construction"
            b" time\n"
            b"     */\n"
            b"    A(int connectionPoolSize) {}\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        # The description wraps; continuation aligns with the
        # column after `@param connectionPoolSize `.
        assert b"     * @param connectionPoolSize the size of " \
            b"the connection pool to allocate at\n" in out
        assert b"     *                           construction" \
            b" time\n" in out

    def test_javadoc_pre_block_preserved_verbatim(self) -> None:
        # `<pre> ... </pre>` interior content is never reflowed,
        # even when individual lines are short.
        src = (
            b"class A {\n"
            b"    /**\n"
            b"     * <pre>\n"
            b"     *   a.foo();\n"
            b"     *   b.bar();\n"
            b"     * </pre>\n"
            b"     */\n"
            b"    int x;\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        assert b"     * <pre>\n" in out
        assert b"     *   a.foo();\n" in out
        assert b"     *   b.bar();\n" in out
        assert b"     * </pre>\n" in out

    def test_javadoc_balanced_prose_preserved(self) -> None:
        # Per the orphan-or-overlong gate: a paragraph whose
        # lines all fit and have NO awkward orphan emits
        # verbatim — the formatter doesn't re-flow developer-
        # authored breaks just because the lines happen to be
        # short. Verifies fixture-02 behavior: a `{@link}` line
        # followed by a balanced prose pair stays untouched.
        src = (
            b"class A {\n"
            b"    /**\n"
            b"     * {@link Bar} is the\n"
            b"     * preferred replacement for this"
            b" deprecated class.\n"
            b"     */\n"
            b"    int x;\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        assert b"     * {@link Bar} is the\n" in out
        assert b"     * preferred replacement for this " \
            b"deprecated class.\n" in out

    def test_field_with_text_block_initializer(
        self,
    ) -> None:
        # Text blocks inside an indented context shift the
        # closing `"""` to +4 from the introducing statement
        # column. Content lines move by the same delta so the
        # rendered string is byte-for-byte unchanged per spec
        # B4 content-preservation.
        out = format_java.format_source(
            b'class A { String s = """\nhello\n"""; }'
        )
        # Closing `"""` lands at column 8 (= statement column 4
        # + 4 indent), and the content line `hello` shifts by
        # the same delta from its source column.
        assert b'    String s = """\n' in out
        assert b'        hello\n        """;\n' in out


# ---------------------------------------------------------------------------
# Emitter (token-stream output buffer)
# ---------------------------------------------------------------------------


class TestEmitterBasics:
    """Verify the column/indent bookkeeping invariants."""

    def test_initial_state(self) -> None:
        e = format_java.Emitter()
        assert e.column == 0
        assert e.line_count == 0
        assert e.indent_level == 0

    def test_write_advances_column(self) -> None:
        e = format_java.Emitter()
        e.write("hello")
        assert e.column == 5
        e.write(" world")
        assert e.column == 11
        assert e.line_count == 0  # no newline yet

    def test_write_rejects_newlines(self) -> None:
        e = format_java.Emitter()
        with pytest.raises(ValueError, match="does not accept newlines"):
            e.write("line1\nline2")

    def test_newline_finalizes_line(self) -> None:
        e = format_java.Emitter()
        e.write("foo")
        e.newline()
        assert e.column == 0
        assert e.line_count == 1
        e.write("bar")
        e.newline()
        assert e.line_count == 2

    def test_indent_push_pop(self) -> None:
        e = format_java.Emitter()
        e.push_indent()
        assert e.indent_level == 1
        e.push_indent()
        assert e.indent_level == 2
        e.pop_indent()
        assert e.indent_level == 1
        e.pop_indent()
        assert e.indent_level == 0

    def test_pop_indent_below_zero_raises(self) -> None:
        e = format_java.Emitter()
        with pytest.raises(ValueError, match="indent_level=0"):
            e.pop_indent()

    def test_write_indent_at_column_zero(self) -> None:
        e = format_java.Emitter()
        e.push_indent()
        e.write_indent()
        assert e.column == 4
        e.push_indent()
        e.write("body")
        e.newline()
        e.write_indent()  # back at column 0 after newline
        assert e.column == 8

    def test_write_indent_rejects_non_empty_line(self) -> None:
        e = format_java.Emitter()
        e.write("foo")
        with pytest.raises(ValueError, match="only valid at column 0"):
            e.write_indent()


class TestEmitterWriteRawLines:
    """Verify multi-line verbatim emission preserves content."""

    def test_single_line_input_continues_current_line(self) -> None:
        e = format_java.Emitter()
        e.write_raw_lines("foo")
        assert e.column == 3
        assert e.line_count == 0

    def test_multiline_finalizes_each_line(self) -> None:
        e = format_java.Emitter()
        e.write_raw_lines("a\nb\nc")
        # 'a' and 'b' should be finalized lines; 'c' is in progress
        assert e.line_count == 2
        assert e.column == 1  # 'c'

    def test_preserves_trailing_whitespace_inside(self) -> None:
        # B4 spec — text-block content is verbatim, including
        # any developer-authored trailing whitespace.
        e = format_java.Emitter()
        e.write_raw_lines('"""\nhello   \nworld\n"""')
        out = e.finish()
        # Each line inside the literal must be preserved exactly.
        assert b'hello   \n' in out

    def test_combines_with_write_after(self) -> None:
        e = format_java.Emitter()
        e.write_raw_lines('"""\nfoo\n"""')
        # After the verbatim block ends, normal write/newline
        # should continue from the open line.
        e.write(";")
        assert e.finish() == b'"""\nfoo\n""";\n'

    def test_column_reflects_last_segment(self) -> None:
        # Column after multi-line emit should equal the length of
        # the final segment, not the total character count.
        e = format_java.Emitter()
        e.write_raw_lines("a\nbb\nccc")
        assert e.column == 3  # 'ccc'
        assert e.line_count == 2  # 'a' and 'bb' finalized

    def test_empty_string_is_noop(self) -> None:
        e = format_java.Emitter()
        e.write("prefix")
        e.write_raw_lines("")
        # No newlines + no content → line untouched.
        assert e.column == 6
        assert e.line_count == 0

    def test_bare_newline_finalizes_line(self) -> None:
        e = format_java.Emitter()
        e.write("prefix")
        e.write_raw_lines("\n")
        # The single newline commits 'prefix' and leaves an empty
        # open line.
        assert e.column == 0
        assert e.line_count == 1


class TestEmitterFinish:
    """Verify finish() produces the right byte output."""

    def test_empty_buffer_returns_empty_bytes(self) -> None:
        e = format_java.Emitter()
        assert e.finish() == b""

    def test_single_line_ends_with_one_newline(self) -> None:
        e = format_java.Emitter()
        e.write("class A {}")
        assert e.finish() == b"class A {}\n"

    def test_multiple_lines_join_with_newline(self) -> None:
        e = format_java.Emitter()
        e.write("class A")
        e.newline()
        e.write("{")
        e.newline()
        e.write("}")
        assert e.finish() == b"class A\n{\n}\n"

    def test_trailing_whitespace_stripped(self) -> None:
        e = format_java.Emitter()
        e.write("foo   ")  # trailing spaces
        e.newline()
        e.write("bar")
        assert e.finish() == b"foo\nbar\n"

    def test_trailing_empty_lines_dropped(self) -> None:
        e = format_java.Emitter()
        e.write("foo")
        e.newline()
        e.newline()
        e.newline()
        assert e.finish() == b"foo\n"

    def test_finish_finalizes_in_progress_line(self) -> None:
        e = format_java.Emitter()
        e.write("incomplete")  # never called newline()
        assert e.finish() == b"incomplete\n"


class TestEmitterTailReserve:
    """Verify the tail-reserve push/restore mechanism.

    Wrap candidates inside an `if` condition, an expression
    statement, etc. consult `Emitter.tail_reserve` to budget for
    trailing tokens (`) {`, `;`) they can't see during their
    own emission. Callers set it via `set_tail_reserve(N)`,
    which returns the previous value so they can restore it.
    """

    def test_default_zero(self) -> None:
        e = format_java.Emitter()
        assert e.tail_reserve == 0

    def test_set_tail_reserve_returns_previous(self) -> None:
        e = format_java.Emitter()
        prev = e.set_tail_reserve(2)
        assert prev == 0
        assert e.tail_reserve == 2

    def test_set_tail_reserve_restores(self) -> None:
        e = format_java.Emitter()
        e.set_tail_reserve(2)
        prev = e.set_tail_reserve(5)
        assert prev == 2
        e.set_tail_reserve(prev)
        assert e.tail_reserve == 2

    def test_set_tail_reserve_nested_push_restore(
        self,
    ) -> None:
        # Idiomatic usage: callers push a new value, do their
        # work, restore the saved previous. Multiple levels of
        # nesting should compose cleanly.
        e = format_java.Emitter()
        prev_a = e.set_tail_reserve(2)
        prev_b = e.set_tail_reserve(e.tail_reserve + 3)
        assert e.tail_reserve == 5
        e.set_tail_reserve(prev_b)
        assert e.tail_reserve == 2
        e.set_tail_reserve(prev_a)
        assert e.tail_reserve == 0


# ---------------------------------------------------------------------------
# Wrap-priority engine helpers
# ---------------------------------------------------------------------------


class TestWrapContext:
    """Verify the WrapContext dataclass.

    Threaded by the per-construct wrap helpers
    (`_emit_method_header_wrapped`, `_emit_class_header_wrapped`,
    etc.) to replace ad-hoc `start_col` arguments. The factory
    `WrapContext.at(start_col)` produces the conventional `+4`
    single-indent and `+8` double-indent continuation columns.
    """

    def test_at_uses_plus_four_and_plus_eight(self) -> None:
        ctx = format_java.WrapContext.at(8)
        assert ctx.start_col == 8
        assert ctx.indent_col == 12
        assert ctx.p3_indent_col == 16

    def test_direct_construction_with_custom_columns(
        self,
    ) -> None:
        # Callers can override the convention if a construct
        # wants a non-standard continuation column.
        ctx = format_java.WrapContext(
            start_col=4, indent_col=20, p3_indent_col=24
        )
        assert ctx.start_col == 4
        assert ctx.indent_col == 20
        assert ctx.p3_indent_col == 24

    def test_is_frozen(self) -> None:
        # Frozen dataclass — mutations should fail. Pinning
        # this invariant guards against accidental aliasing
        # bugs in wrap helpers that pass the same ctx down
        # multiple recursion levels.
        #
        # Python 3.11+ raises `FrozenInstanceError` from
        # `dataclasses`; earlier 3.10 still raises a plain
        # `AttributeError`. The narrow catch ensures an
        # unrelated typo or import error in the test doesn't
        # silently pass this assertion.
        ctx = format_java.WrapContext.at(0)
        with pytest.raises(
            (dataclasses.FrozenInstanceError, AttributeError)
        ):
            ctx.start_col = 99  # type: ignore[misc]

    def test_uses_slots_no_dict(self) -> None:
        # `slots=True` keeps WrapContext small (used in deep
        # recursion). Verify there's no `__dict__`.
        ctx = format_java.WrapContext.at(0)
        assert not hasattr(ctx, "__dict__")


class TestTryPriorities:
    """Verify the try_priorities wrap-priority engine.

    Each candidate emits via the shared emitter; the engine
    rolls back between candidates and commits the first one
    whose output stays within `_MAX_LINE - tail_reserve`.
    Falls back to the last candidate when all overflow (the
    spec C1 "emit + warn" rule).
    """

    def test_commits_first_candidate_that_fits(self) -> None:
        e = format_java.Emitter()

        def p1() -> None:
            e.write("short")

        def p2() -> None:
            e.write("x" * 100)

        index = format_java.try_priorities(e, [p1, p2])
        assert index == 0
        assert e.finish() == b"short\n"

    def test_falls_through_to_later_candidates(self) -> None:
        e = format_java.Emitter()

        def p1() -> None:
            e.write("x" * 100)  # overflow

        def p2() -> None:
            e.write("ok")

        index = format_java.try_priorities(e, [p1, p2])
        assert index == 1
        assert e.finish() == b"ok\n"

    def test_commits_last_when_all_overflow(self) -> None:
        # spec C1: emit + warn — when no candidate fits, the
        # last one is left committed rather than refused.
        # Both candidates emit past `_MAX_LINE`; the test
        # references the constant so it remains correct if
        # the line-length cap is ever changed.
        e = format_java.Emitter()
        long_first = "a" * (format_java._MAX_LINE + 10)
        long_last = "b" * (format_java._MAX_LINE + 20)

        def p1() -> None:
            e.write(long_first)

        def p2() -> None:
            e.write(long_last)

        index = format_java.try_priorities(e, [p1, p2])
        assert index == 1
        assert e.finish() == (long_last + "\n").encode("utf-8")

    def test_buffer_rolled_back_between_candidates(
        self,
    ) -> None:
        # Partial output from a failed candidate must not leak
        # into the committed output.
        e = format_java.Emitter()

        def p1() -> None:
            e.write("PARTIAL")
            e.write("x" * 80)  # combined: overflow

        def p2() -> None:
            e.write("CLEAN")

        format_java.try_priorities(e, [p1, p2])
        out = e.finish()
        assert b"PARTIAL" not in out
        assert out == b"CLEAN\n"

    def test_respects_tail_reserve(self) -> None:
        # With `tail_reserve = 5`, the effective max is
        # `_MAX_LINE - 5`, so an emission of `_MAX_LINE - 2`
        # chars overflows and should fall through to the next
        # candidate. Anchored to the constant so the test
        # stays correct if `_MAX_LINE` is ever changed.
        reserve = 5
        e = format_java.Emitter()
        e.set_tail_reserve(reserve)

        def p1() -> None:
            e.write("x" * (format_java._MAX_LINE - 2))

        def p2() -> None:
            e.write("y" * (format_java._MAX_LINE - reserve - 5))

        index = format_java.try_priorities(e, [p1, p2])
        assert index == 1

    def test_preserves_prior_buffer_state(self) -> None:
        # Content emitted BEFORE try_priorities is not touched
        # by rollback — only the speculative emissions are
        # rolled back.
        e = format_java.Emitter()
        e.write("PREFIX ")

        def p1() -> None:
            e.write("y" * 80)  # overflow

        def p2() -> None:
            e.write("ok")

        format_java.try_priorities(e, [p1, p2])
        assert e.finish() == b"PREFIX ok\n"


# ---------------------------------------------------------------------------
# Leaf-node dispatch
# ---------------------------------------------------------------------------


def _find_first(node, type_name: str):
    """Return the first descendant of `node` with the given type."""
    if node.type == type_name:
        return node
    for child in node.children:
        found = _find_first(child, type_name)
        if found is not None:
            return found
    return None


@pytest.mark.parametrize("src_bytes, node_type, expected", [
    (b"class A { int x = 42; }",
     "decimal_integer_literal", "42"),
    (b"class A { long L = 0xffL; }",
     "hex_integer_literal", "0xffL"),
    (b"class A { int o = 077; }",
     "octal_integer_literal", "077"),
    (b"class A { int b = 0b1010; }",
     "binary_integer_literal", "0b1010"),
    (b"class A { double d = 1.5e-3; }",
     "decimal_floating_point_literal", "1.5e-3"),
    (b"class A { char c = 'a'; }",
     "character_literal", "'a'"),
    (b'class A { String s = "hello"; }',
     "string_literal", '"hello"'),
    (b"class A { Object o = null; }",
     "null_literal", "null"),
    (b"class A { boolean b = true; }",
     "true", "true"),
    (b"class A { boolean b = false; }",
     "false", "false"),
    (b"class A { void m() { this.x = 1; } }",
     "this", "this"),
    (b"class A { void m() { super.x = 1; } }",
     "super", "super"),
    # The first identifier in any class declaration is the class
    # name, which gives a stable target across grammar versions.
    (b"class HelloWorld {}",
     "identifier", "HelloWorld"),
    (b"class A { String s; }",
     "type_identifier", "String"),
    # Triple-quoted text blocks (Java 15+) are still 'string_literal'
    # in the tree-sitter-java grammar. The leaf emitter re-indents
    # contents so the closing `"""` lands at +4 from the introducing
    # column. For this raw-emitter test the indent_level is 0 and
    # the source already has the closing `"""` at col 4, so the
    # rendered output matches the source byte-for-byte (delta == 0).
    (b'class A { String s = """\n    block\n    """; }',
     "string_literal", '"""\n    block\n    """'),
])
def test_leaf_emit_writes_verbatim(
    src_bytes: bytes, node_type: str, expected: str
) -> None:
    """Each registered leaf emitter writes the node's source text."""
    tree = format_java.parse_source(src_bytes)
    assert not format_java.has_parse_errors(tree)
    node = _find_first(tree.root_node, node_type)
    assert node is not None, f"no {node_type!r} node in {src_bytes!r}"

    emitter = format_java.Emitter()
    format_java._emit_node(emitter, src_bytes, node)
    assert emitter.finish() == (expected + "\n").encode("utf-8")


class TestMethodReferenceKeepsEveryPart:
    """`RECEIVER::<TYPES>NAME` emitted only its first named part after
    `::`, so a type witness dropped the method name (`String::<T>`),
    and the anonymous `new` keyword of a constructor reference
    (`Foo::<T>new`) was never emitted at all — invalid Java either
    way, with no comment lost for the guard to catch."""

    @pytest.mark.parametrize(
        "expression",
        [
            "String::<T>valueOf",
            "this::<A, B>map",
            "String::valueOf",
            "Foo::new",
            "super::toString",
            "int[]::new",
            "List<String>::size",
            "Foo::<T>new",
            "ArrayList::<String>new",
            "Outer.super::baz",
        ],
    )
    def test_round_trips(self, expression: str) -> None:
        src = (
            "class T\n{\n    void m()\n    {\n"
            f"        run({expression});\n    }}\n}}\n"
        )
        assert format_java.format_source(src.encode()).decode() == src


class TestOverlongArgumentRowScan:
    """`_earlier_argument_on_row` decides whether an over-long argument
    would sit behind an earlier argument of an ENCLOSING call. Only a
    `,` that separates arguments counts: not one inside a string, a
    char literal or type arguments, and not one before an `=`, `->`,
    `{` or `;`."""

    @pytest.mark.parametrize(
        "prefix, expected",
        [
            ("        assertThat(e.getMessage(), is(equalTo(", True),
            ("        assertEquals(keySingle, foo(", True),
            ('        foo("a, b", bar(', True),
            ("        foo(a < b, bar(", True),
            ("        long x = scheduling.getJsonNumber(", False),
            ("        list.forEach(x -> foo(", False),
            ('        foo("x -> y" + bar(', False),
            ("        foo(',' + bar(", False),
            ("        Map<String, Integer> m = foo(", False),
            ("        m = new HashMap<String, Integer>(", False),
            ("        use(new Pair<String, Map<K, V>>(", False),
            ("        for (Entry<K, V> e : get(", False),
            ("        return (Map<A, B>) foo(", False),
            ("        if (a == b) foo(", False),
            ("        if (a >= b) foo(", False),
        ],
    )
    def test_scan(self, prefix: str, expected: bool) -> None:
        assert format_java._earlier_argument_on_row(prefix) is expected


class TestCommentedConditionAdvisory:
    """A developer-wrapped condition holding a comment is kept as
    written; it warns once when its CODE passes 80, and never for a
    row whose only overflow is the trailing comment."""

    @staticmethod
    def _warnings(condition_rows: str) -> list:
        src = (
            "class T\n{\n    void m()\n    {\n"
            f"        while ({condition_rows}) {{\n"
            "            run();\n        }\n    }\n}\n"
        )
        warnings: list = []
        format_java.format_source(src.encode(), warnings_out=warnings)
        return warnings

    def test_code_past_80_warns_once(self) -> None:
        warnings = self._warnings(
            "a" * 35 + " && " + "b" * 44 + "\n               // why\n"
            "               && c"
        )
        assert len(warnings) == 1
        assert "condition wrap" in warnings[0].message
        assert "holds a comment" in warnings[0].message

    def test_trailing_comment_overflow_is_silent(self) -> None:
        warnings = self._warnings(
            "aaaaaaaaaaaaaaaa && bbbbbbbbbbbbb // explain why this "
            "condition is required here ok\n               && cccc"
        )
        assert warnings == []


class TestFormatterWarnings:
    """Cover the formatter's non-blocking advisory channel.

    `format_source(source, warnings_out=...)` populates the
    supplied list with `FormatterWarning` records for layout
    corner cases the formatter cannot fully canonicalize
    (currently: source-preserved arg lists whose continuation
    columns fall below the surrounding indent level — the
    string-literal-with-low-author-chosen-break shape).

    The advisory is informational only; the formatter still
    emits an 80-char-compliant layout. The warning surfaces to
    stderr via `format_file.py` / `format_java.py --format` so
    adopters know which spots warrant manual literal splitting.
    """

    def test_no_warning_for_canonical_code(self) -> None:
        src = (
            b"public class A {\n"
            b"    void m() { f(x); }\n"
            b"}\n"
        )
        warnings: list[format_java.FormatterWarning] = []
        format_java.format_source(src, warnings_out=warnings)
        assert warnings == []

    def test_warning_for_source_preserve_overflow(self) -> None:
        # Under 0.5.0 item 4: source-preserve column-remaps the
        # arg list to `block + 4`. When the contained string
        # literal is long enough that the remapped line still
        # exceeds 80 chars, the formatter fires a
        # `FormatterWarning` advisory (the literal can't be
        # split by the formatter — that's a developer code
        # change). The line will overflow on disk; checkstyle
        # is expected to surface the LineLength violation, and
        # the advisory tells the developer which site to split.
        src = (
            b"public class A {\n"
            b"    void m() {\n"
            b"        if (true) {\n"
            b"            if (true) {\n"
            b"                throw new RuntimeException(\n"
            b'      "some quite long error message that the developer authored at low column");\n'
            b"            }\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        warnings: list[format_java.FormatterWarning] = []
        format_java.format_source(src, warnings_out=warnings)
        # Exactly one overflow-advisory site in this input;
        # the uniqueness filter ensures we see it once even
        # if the wrap-engine speculates over the same node at
        # multiple indent levels.
        assert len(warnings) == 1
        # Under 0.5.2 F, source-preserve declines when a
        # shift-up would overflow, so this input falls through to
        # the wrap engine. Under 0.8.0 the literal cannot fit
        # within 80 chars at any column, so it stays after its
        # `(` rather than spending a row to overflow anyway, and
        # the advisory names the argument as the cause. Pinning
        # that message ensures a regression that re-enabled the
        # mechanical shift-up (which would fire the older
        # "source-preserved arg list overflows" message instead)
        # would be caught.
        for warning in warnings:
            assert warning.line > 0
            assert warning.column > 0
            assert "argument is 73 chars" in warning.message
            assert (
                "cannot fit within 80 chars at any position"
                in warning.message
            )

    def test_warning_for_single_call_that_cannot_fit(self) -> None:
        # 0.8.0: a single call (`name.m()`, `this.x.m()`) that does
        # not fit even with a break before its `.` stays on one row
        # and says so. Before, the receiver's field-access advisory
        # fired instead, measured only the receiver (82 for a 95-wide
        # row) and claimed there was nowhere to break; a call with a
        # short receiver and a long method name fired nothing.
        src = (
            b"public class A {\n"
            b"    void m() {\n"
            b"        if (a) {\n"
            b"            if (b) {\n"
            b"                this.someReplicationProviderInstanceWithAnExtremelyLongNameIndeed.initialize();\n"
            b"                someReplicationProvider.initializeTheConnectionProviderNowWithAVeryLongMethodName();\n"
            b"            }\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        warnings: list[format_java.FormatterWarning] = []
        out = format_java.format_source(src, warnings_out=warnings)
        rows = [
            row for row in out.decode().split("\n") if "initialize" in row
        ]
        assert [w.width for w in warnings] == [len(row) for row in rows]
        assert [w.width for w in warnings] == [95, 100]
        for warning in warnings:
            assert warning.message.startswith(
                "method call wrap could not fit within 80 chars"
            )
            assert "Even with a break before `.initialize" in warning.message

    def test_no_warning_for_a_wrapped_try_header_that_fits(self) -> None:
        # 0.8.0: a single-resource header reserved `) {` while laying
        # out its resource, but a wrapped header puts `{` on its own
        # row, so a 79-column row was judged 81 and warned.
        src = (
            b"class T\n{\n    void m() throws Exception\n    {\n"
            b"        if (a) {\n"
            b"            try (PreparedStatement ps = conn.prepareStatement("
            b'"SELECT COUNT(*) FROM sz_follow_up_tasks WHERE signature = ?"))'
            b" {\n                run();\n            }\n        }\n    }\n}\n"
        )
        warnings: list[format_java.FormatterWarning] = []
        out = format_java.format_source(src, warnings_out=warnings)
        assert warnings == []
        assert max(len(row) for row in out.decode().split("\n")) <= 80

    def test_warning_for_binary_wrap_overflow(self) -> None:
        # Item 11: when the binary cascade commits its C1
        # emit + warn fallback with a line wider than 80
        # chars, a `FormatterWarning` advisory fires. Driven
        # by a long string literal that doesn't fit at any
        # break point the wrap engine can choose.
        src = (
            b"public class A {\n"
            b"    void m() {\n"
            b"        if (this.isClosed()) {\n"
            b"            throw new IllegalStateException(\n"
            b'                "This WorkerThreadPool has already been marked '
            b'as closed and the "\n'
            b'                    + "threads have been shutdown.");\n'
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        warnings: list[format_java.FormatterWarning] = []
        format_java.format_source(src, warnings_out=warnings)
        assert len(warnings) >= 1
        sites = [w.message for w in warnings]
        assert any(
            "binary expression wrap could not fit" in m
            for m in sites
        )

    def test_warnings_unique_by_source_position(self) -> None:
        # Speculative wrap-engine emits can revisit the same
        # arg-list at different indent_level values; the
        # advisory must be made unique by (line, column) so the
        # developer doesn't see duplicate hits.
        src = (
            b"public class A {\n"
            b"    void m() {\n"
            b"        if (true) {\n"
            b"            if (true) {\n"
            b"                throw new RuntimeException(\n"
            b'      "some quite long error message that the developer authored at low column");\n'
            b"            }\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        warnings: list[format_java.FormatterWarning] = []
        format_java.format_source(src, warnings_out=warnings)
        # Sanity: the input intentionally triggers the
        # advisory, so we expect at least one warning — an
        # empty list would make the uniqueness assertion
        # vacuously true and mask a regression where the
        # advisory stops firing entirely.
        assert len(warnings) >= 1
        positions = [(w.line, w.column) for w in warnings]
        assert len(positions) == len(set(positions))

    def test_warning_for_assignment_expression_overflow(self) -> None:
        # 0.6.0: `_emit_assignment_expression` mirrors
        # `_emit_variable_declarator`'s Step 3 backtrack pattern
        # and fires the C1 emit-and-warn advisory when the
        # committed break-at-`=` shape still overflows because
        # the RHS cannot be broken further (long literal). The
        # input below is a bare re-assignment (`msg = "…";`) at
        # deep indent — inline overflows, break-at-`=` also
        # overflows because the string literal cannot be split
        # by the formatter, so the advisory fires.
        src = (
            b"public class A {\n"
            b"    void m() {\n"
            b"        String msg = null;\n"
            b"        if (true) {\n"
            b"            if (true) {\n"
            b"                msg "
            b'= "a quite long string literal that the developer '
            b'placed at a low column";\n'
            b"            }\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        warnings: list[format_java.FormatterWarning] = []
        format_java.format_source(src, warnings_out=warnings)
        assert len(warnings) >= 1
        sites = [w.message for w in warnings]
        assert any(
            "assignment wrap could not fit" in m for m in sites
        )

    def test_warning_for_variable_declarator_overflow(self) -> None:
        # 0.6.0: `_emit_variable_declarator` fires the C1
        # emit-and-warn advisory when its break-at-`=` shape
        # still overflows (matches assignment_expression's
        # sibling behavior). The input is a
        # variable_declarator at deep indent whose RHS is a
        # single atomic literal.
        src = (
            b"public class A {\n"
            b"    void m() {\n"
            b"        if (true) {\n"
            b"            if (true) {\n"
            b"                String s "
            b'= "a quite long string literal that the developer '
            b'placed at a low column";\n'
            b"            }\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        warnings: list[format_java.FormatterWarning] = []
        format_java.format_source(src, warnings_out=warnings)
        assert len(warnings) >= 1
        sites = [w.message for w in warnings]
        assert any(
            "variable declarator wrap could not fit" in m
            for m in sites
        )

    def test_warning_omits_when_warnings_out_is_none(self) -> None:
        # API contract: when caller doesn't supply
        # `warnings_out`, format_source still emits formatted
        # output normally; the warnings are simply discarded.
        src = (
            b"public class A {\n"
            b"    void m() {\n"
            b"        if (true) {\n"
            b"            if (true) {\n"
            b"                throw new RuntimeException(\n"
            b'      "some quite long error message that the developer authored at low column");\n'
            b"            }\n"
            b"        }\n"
            b"    }\n"
            b"}\n"
        )
        # No exception, just discards the warnings.
        format_java.format_source(src)


class TestAnnotationTypeDeclaration:
    """Cover `_emit_annotation_type_declaration` and
    `_emit_annotation_type_element_declaration` end-to-end via
    `format_source`. The fixture harness exercises golden-file
    equality; these unit tests pin specific shape decisions
    (Allman brace, no body padding for empty types, the
    `default` clause, modifier preservation) without depending
    on the full fixture infrastructure.
    """

    def test_empty_annotation_type_uses_allman_brace(self) -> None:
        # Bare `@interface` with no members should emit the
        # Allman brace shape with no body padding — the inside
        # of `{` and `}` is empty, with `}` on its own line.
        src = b"public @interface Empty {}\n"
        out = format_java.format_source(src)
        assert out == (
            b"public @interface Empty\n"
            b"{\n"
            b"}\n"
        )

    def test_element_with_default_clause(self) -> None:
        # Element-shape emitter must produce `TYPE NAME() default
        # VALUE;` with single spaces around `default` and no space
        # before the `()` parameter list.
        src = (
            b"public @interface Configured {\n"
            b'    String value() default "";\n'
            b"}\n"
        )
        out = format_java.format_source(src)
        assert out == (
            b"public @interface Configured\n"
            b"{\n"
            b'    String value() default "";\n'
            b"}\n"
        )

    def test_element_without_default_clause(self) -> None:
        # Required elements (no `default`) emit `TYPE NAME();`
        # with no trailing `default` token.
        src = (
            b"public @interface Required {\n"
            b"    String name();\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        assert out == (
            b"public @interface Required\n"
            b"{\n"
            b"    String name();\n"
            b"}\n"
        )

    def test_multiple_elements_mix_required_and_defaulted(
        self,
    ) -> None:
        # Mixed element list with primitive default, string
        # default, and a required (no-default) element — covers
        # the dispatch through several value-expression shapes.
        src = (
            b"public @interface Config {\n"
            b'    String value() default "";\n'
            b"    int priority() default 0;\n"
            b"    Class<?>[] types();\n"
            b"}\n"
        )
        out = format_java.format_source(src)
        assert out == (
            b"public @interface Config\n"
            b"{\n"
            b'    String value() default "";\n'
            b"    int priority() default 0;\n"
            b"    Class<?>[] types();\n"
            b"}\n"
        )

    def test_modifiers_and_meta_annotations_preserved(self) -> None:
        # Modifiers on an annotation type include both keyword
        # modifiers (e.g. `public`) and meta-annotations applied
        # to the annotation type itself (`@Retention(...)`). All
        # of them must survive the format pass and stay one-
        # annotation-per-line above the declaration.
        src = (
            b"import java.lang.annotation.Retention;\n"
            b"import java.lang.annotation.RetentionPolicy;\n"
            b"\n"
            b"@Retention(RetentionPolicy.RUNTIME)\n"
            b"public @interface Marker {}\n"
        )
        out = format_java.format_source(src)
        assert out == (
            b"import java.lang.annotation.Retention;\n"
            b"import java.lang.annotation.RetentionPolicy;\n"
            b"\n"
            b"@Retention(RetentionPolicy.RUNTIME)\n"
            b"public @interface Marker\n"
            b"{\n"
            b"}\n"
        )


class TestEmitNodeDispatch:
    """Verify the dispatch helper's error path."""

    def test_unknown_node_type_raises(self) -> None:
        # `module_declaration` is intentionally out-of-scope for
        # 0.3.0 (see the plan's "Out of scope: module-info.java")
        # — no consumer project uses Java modules, and the
        # grammar diverges enough to deserve its own phase. The
        # dispatcher's refusal path is exercised by trying to
        # emit a module declaration: `No emitter registered`.
        src = (
            b"module com.foo { requires java.base; }"
        )
        tree = format_java.parse_source(src)
        stmt = _find_first(tree.root_node, "module_declaration")
        assert stmt is not None
        emitter = format_java.Emitter()
        with pytest.raises(
            NotImplementedError, match="No emitter registered"
        ):
            format_java._emit_node(emitter, src, stmt)

    # block is now a registered emitter (Phase 2i) for the
    # control-flow same-line-brace form. Method-declaration
    # bodies continue to be emitted inline by
    # `_emit_method_declaration` (Allman form), which doesn't
    # dispatch through `block`. The former
    # `test_block_not_yet_handled` is dropped now that the
    # dispatch is registered.


# ---------------------------------------------------------------------------
# CLI smoke tests
# ---------------------------------------------------------------------------


def _run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    script = (
        _SCRIPTS_DIR / "format_java.py"
    )
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestCli:
    """Exercise the script's CLI surface end-to-end."""

    def test_check_grammar_succeeds(self) -> None:
        result = _run_cli(["--check-grammar"])
        assert result.returncode == 0, result.stderr
        assert "grammar OK" in result.stdout

    def test_version_reports_pin(self) -> None:
        result = _run_cli(["--version"])
        assert result.returncode == 0
        assert format_java.__version__ in result.stdout
        assert (
            format_java.GRAMMAR_VERSION["tree-sitter-java"]
            in result.stdout
        )

    def test_no_args_exits_nonzero(self) -> None:
        # format_java.py is deliberately not the end-user entry
        # point during incremental rollout — running with no
        # flags must fail loudly rather than silently no-op or
        # damage the input.
        result = _run_cli([])
        assert result.returncode != 0
        assert "not the end-user formatter entry point" in (
            result.stderr.lower()
        )

    def test_parse_unknown_file_exits_nonzero(
        self, tmp_path: Path
    ) -> None:
        missing = tmp_path / "does_not_exist.java"
        result = _run_cli(["--parse", str(missing)])
        assert result.returncode != 0
        assert "no such file" in result.stderr.lower()

    def test_parse_clean_file(self, tmp_path: Path) -> None:
        java = tmp_path / "OK.java"
        java.write_text(
            "public class OK { public int x = 1; }\n",
            encoding="utf-8",
        )
        result = _run_cli(["--parse", str(java)])
        assert result.returncode == 0, result.stderr
        assert "clean" in result.stdout
        assert "root=program" in result.stdout

    def test_parse_broken_file_writes_error_to_stderr(
        self, tmp_path: Path
    ) -> None:
        java = tmp_path / "Broken.java"
        java.write_text(
            "public class Broken { public void run() {\n",
            encoding="utf-8",
        )
        result = _run_cli(["--parse", str(java)])
        assert result.returncode != 0
        # The diagnostic line itself should be on stderr, not just
        # the word "errors" — verifies the routing decision in
        # format_java.py:_main() rather than incidental output.
        assert f"parsed {java}" in result.stderr
        assert "errors)" in result.stderr
        # The success diagnostic should NOT be on stdout when the
        # parse failed — that's the asymmetry the routing fixes.
        assert "clean" not in result.stdout
        assert f"parsed {java}" not in result.stdout


# ---------------------------------------------------------------------------
# Nested-call wrap helpers (0.7.0)
# ---------------------------------------------------------------------------


def _nodes_of_type(root, node_type: str) -> list:
    """Every node of `node_type` under `root`, in pre-order.

    Pre-order means outermost first, which is what the nested-call
    predicates are asked about. Shared by the helpers below rather
    than re-declared as a local `visit` closure in each one.
    """
    found = []

    def visit(node) -> None:
        if node.type == node_type:
            found.append(node)
        for child in node.children:
            visit(child)

    visit(root)
    return found


def _arg_lists_of(snippet: str) -> list:
    """ALL `argument_list` nodes in a method body, outermost first.

    Named for what it returns: an earlier name promised the FIRST
    one while the body returned the whole list, and callers rely on
    getting all of them (`any(...)` / `none(...)` over the results).

    `snippet` is a single statement, wrapped in a minimal class so
    it parses.
    """
    src = (
        "class A { void m() { " + snippet + " } }"
    ).encode()
    tree = format_java.parse_source(src)
    found = _nodes_of_type(tree.root_node, "argument_list")
    assert found, f"no argument_list parsed from: {snippet}"
    return found


class TestIsNestedOrChainedCall:
    """Lock the traversal in `_is_nested_or_chained_call`.

    The predicate decides where the 0.7.0 nested-call rules apply,
    so its coverage is a behavioral contract rather than an
    implementation detail. The False cases are as important as the
    True ones: each is a parent shape the rules deliberately do NOT
    reach, and a silent change there would widen the rules without
    anyone noticing.
    """

    @pytest.mark.parametrize(
        "snippet, expected",
        [
            # Positional argument of another call.
            ("outer(inner(a, b));", True),
            ("outer(x, inner(a, b));", True),
            # Receiver of a method chain.
            ("builder(a, b).build();", True),
            # Constructors count as calls in both positions.
            ("outer(new Foo(a, b));", True),
            ("new Foo(a, b).bar();", True),
            # An EXPRESSION-bodied lambda is transparent: the inner
            # call is still embedded in `run(…)`, and the reader
            # still has to track both at once.
            ("run(() -> inner(a, b));", True),
            ("run(x, () -> inner(a, b));", True),
            ("run(() -> new Foo(a, b));", True),
            # Curried lambdas resolve to the enclosing construct.
            ("run(a -> b -> inner(a, b));", True),
            # A BLOCK-bodied lambda is opaque: the call is a
            # statement at its own indent, sharing its line with
            # nothing, so the greedy shapes read fine.
            ("run(() -> { inner(a, b); });", False),
            ("run(() -> { var y = inner(a, b); });", False),
            # A lambda that is not itself embedded stays False.
            ("var f = () -> inner(a, b);", False),
            # Parent shapes the rules deliberately do not reach.
            ("var x = (inner(a, b));", False),
            ("var x = (Cast) inner(a, b);", False),
            ("var x = flag ? inner(a, b) : other;", False),
            ("var x = inner(a, b) + other;", False),
            ("var x = inner(a, b).field;", False),
            ("var x = inner(a, b)[0];", False),
            ("inner(a, b);", False),
        ],
    )
    def test_traversal(self, snippet: str, expected: bool) -> None:
        arg_lists = _arg_lists_of(snippet)
        # Every argument_list in the snippet is tested, not just
        # one: for the True cases it is the inner call's list that
        # qualifies, and for the False cases no list in the snippet
        # may qualify. So the assertion is SOME match for True and
        # NONE for False.
        results = [
            format_java._is_nested_or_chained_call(node)
            for node in arg_lists
        ]
        assert any(results) is expected, (
            f"{snippet!r} -> {results}"
        )

    def test_never_raises_on_detached_node(self) -> None:
        """The `program` root has no parent, so the walk must
        return False rather than raising on the missing parent.

        The node passed is the root itself, not an argument list —
        this pins the boundary case, not a nesting rule.
        """
        tree = format_java.parse_source(b"class A { }")
        assert (
            format_java._is_nested_or_chained_call(tree.root_node)
            is False
        )


class TestIsAnonymousClass:
    """`new Foo() { … }` owns its rows; `new Foo()` does not."""

    def test_anonymous_class_detected(self) -> None:
        tree = format_java.parse_source(
            b"class A { void m() { "
            b"run(new Runnable() { public void r() { } }); } }"
        )
        found = _nodes_of_type(
            tree.root_node, "object_creation_expression"
        )
        assert found
        assert format_java._is_anonymous_class(found[0]) is True

    def test_plain_constructor_is_not_anonymous(self) -> None:
        tree = format_java.parse_source(
            b"class A { void m() { run(new Foo(a)); } }"
        )
        found = _nodes_of_type(
            tree.root_node, "object_creation_expression"
        )
        assert found
        assert format_java._is_anonymous_class(found[0]) is False

    def test_non_creation_node_is_not_anonymous(self) -> None:
        tree = format_java.parse_source(b"class A { }")
        assert (
            format_java._is_anonymous_class(tree.root_node) is False
        )


def _sole_arg_of(snippet: str):
    """The single argument of the snippet's outermost call."""
    arg_lists = _arg_lists_of(snippet)
    args = list(arg_lists[0].named_children)
    assert len(args) == 1, f"{snippet!r} -> {len(args)} args"
    return args[0]


class TestIsTextBlock:
    """A text block must be recognized through `string_literal`.

    tree-sitter-java exposes NO `text_block` node type, so the
    obvious `node.type == "text_block"` test silently never
    fires. `_arg_owns_its_rows` carried exactly that dead test
    until 0.7.0, which made a text-block argument look like an
    ordinary argument that had wrapped.
    """

    def test_grammar_has_no_text_block_node_type(self) -> None:
        """Pin the grammar fact the helper exists to work around.

        If a future tree-sitter-java DOES introduce a
        `text_block` node, this fails and `_is_text_block`
        should be revisited rather than left keying on the
        delimiter.
        """
        tree = format_java.parse_source(
            b'class A { void m() { f("""\n  hi\n  """); } }'
        )
        assert _nodes_of_type(tree.root_node, "text_block") == []

    @pytest.mark.parametrize(
        "snippet, expected",
        [
            ('f("""\n  hi\n  """);', True),
            # An empty text block still has `"""` delimiters.
            ('f("""\n""");', True),
            # An ordinary string literal must NOT match.
            ('f("hi");', False),
            ('f(42);', False),
        ],
    )
    def test_detection(self, snippet: str, expected: bool) -> None:
        arg = _sole_arg_of(snippet)
        assert format_java._is_text_block(arg) is expected

    def test_text_block_owns_its_rows(self) -> None:
        arg = _sole_arg_of('f("""\n  hi\n  """);')
        assert format_java._arg_owns_its_rows(arg) is True

    def test_text_block_argument_stays_on_the_call_line(
        self,
    ) -> None:
        """A text block is inherent multi-row, not a wrap.

        Regression lock: while the dead `text_block` test stood,
        the trailing text block was treated as an argument that
        had wrapped, so the whole list escalated and the literal
        was pushed onto its own line.
        """
        src = (
            b"public class A\n{\n    void m()\n    {\n"
            b'        engine.addRecord(SzRecordKey.of(SRC, "ABC"), """\n'
            b"            { }\n"
            b'            """);\n'
            b"    }\n}\n"
        )
        out = format_java.format_source(src)
        out = out.decode()
        assert 'of(SRC, "ABC"), """' in out


class TestTextBlockShiftPreservesValue:
    """A text block's compiled value must survive re-indenting.

    `_emit_text_block` shifts every line so the closing `\"\"\"`
    reaches its target column. A uniform shift is safe: JLS
    3.10.6 strips the MINIMUM leading whitespace across the
    non-blank content lines AND the closing delimiter's line, so
    moving them together moves that minimum too.

    What is not safe is clamping one line at column 0 while its
    neighbors shift. The emitter used to do exactly that, on
    the stated belief that content is never left of the closing
    delimiter because "the compiler will reject" it. The
    compiler does not: the delimiter is one participant in the
    minimum, not a floor. `String s = \"\"\"\\nAAAA\\n    BBBB\\n
    \"\"\"` with the delimiter far right compiles fine and prints
    `AAAA\\n    BBBB\\n` — and the formatter silently turned it
    into `AAAA\\nBBBB\\n`, changing what the program prints.
    """

    @staticmethod
    def _relative_shape(text: str) -> list[tuple[int, str]]:
        """The text block as JLS 3.10.6 renders it: each line's
        indent relative to the smallest in the block, paired
        with the line's content.

        The content half matters. An indent-only comparison
        would pass a formatter that dropped, duplicated or
        rewrote a content line while leaving the indentation
        pattern intact, which is exactly the class of bug this
        test exists to catch.
        """
        lines = text.split("\n")
        start = next(
            i for i, line in enumerate(lines)
            if line.rstrip().endswith('"""')
        )
        end = next(
            i for i in range(start + 1, len(lines))
            if '"""' in lines[i]
        )
        raw = lines[start + 1:end + 1]
        non_blank = [line for line in raw if line.strip() != ""]
        floor = min(
            len(line) - len(line.lstrip(" ")) for line in non_blank
        )
        # Blank lines are kept in the result even though JLS
        # strips their whitespace: they still contribute a
        # newline to the string, so dropping one changes the
        # value. Filtering them out — as an earlier version of
        # this helper did — left the guard unable to see that.
        return [
            ("", "") if line.strip() == ""
            else (
                len(line) - len(line.lstrip(" ")) - floor,
                line.strip(),
            )
            for line in raw
        ]

    @pytest.mark.parametrize(
        "first, second, closing",
        [
            (0, 4, 16),   # content entirely left of the closing
            (16, 8, 32),  # straddling it
            (24, 0, 32),  # far left, large shift
            (8, 12, 8),   # the ordinary case, delimiter at the floor
            (4, 8, 0),    # delimiter left of everything
        ],
    )
    @pytest.mark.parametrize("blank_between", [False, True])
    def test_relative_indentation_survives(
        self,
        first: int,
        second: int,
        closing: int,
        blank_between: bool,
    ) -> None:
        gap = "\n" if blank_between else ""
        src = (
            "public class A\n{\n    void m()\n    {\n"
            '        String s = go("""\n'
            f"{' ' * first}AAAA\n{gap}{' ' * second}BBBB\n"
            f"{' ' * closing}\"\"\");\n"
            "    }\n}\n"
        )
        out = format_java.format_source(src.encode())
        out = out.decode()
        assert self._relative_shape(out) == self._relative_shape(src), (
            f"re-indent changed the string's value\n{out}"
        )


class TestUnwrapParens:
    """Redundant parentheses must not change a shape decision."""

    @pytest.mark.parametrize(
        "snippet, inner_type",
        [
            ("f((a));", "identifier"),
            ("f(((a)));", "identifier"),
            ("f(a);", "identifier"),
            ("f((x -> { g(); }));", "lambda_expression"),
        ],
    )
    def test_strips_every_layer(
        self, snippet: str, inner_type: str
    ) -> None:
        arg = _sole_arg_of(snippet)
        assert format_java._unwrap_parens(arg).type == inner_type

    def test_parenthesized_block_lambda_owns_its_rows(self) -> None:
        """`((k, v) -> { … })` is still a block-bodied lambda.

        Without the unwrap the spare paren layer hides the
        lambda, the argument looks like one that wrapped, and
        the call escalates — moving the body a level deeper for
        a paren the author merely happened to type.
        """
        arg = _sole_arg_of("f(((k, v) -> { g(); }));")
        assert format_java._arg_owns_its_rows(arg) is True

    def test_non_paren_node_is_returned_unchanged(self) -> None:
        """A node that is not a paren group is passed through.

        Deliberately NOT a claim about the `if not named: break`
        guard inside the loop: that guard is unreachable from
        Java source, since neither `()` nor `(/* c */)` is a
        valid expression, so no test here can exercise it. It
        stays as a cheap structural stop rather than because a
        case is known to reach it.
        """
        tree = format_java.parse_source(b"class A { }")
        root = tree.root_node
        assert root.type == "program"
        assert format_java._unwrap_parens(root) is root

    def test_parenthesized_call_breaks_before_its_argument(
        self,
    ) -> None:
        """A parenthesized call wraps like a bare one.

        A SHAPE lock, not a route test, despite living beside the
        `_unwrap_parens` unit tests. It fails if this construct
        stops reaching the P4 candidates — the assertion below is
        on emitted layout, and the input is a single long line
        that only P4 breaks this way.

        What it does NOT do is discriminate the unwrap at the
        nested-call rule's own type test. That test was unwrapped
        for uniformity with its three siblings, and reverting just
        it changes nothing observable: with or without it a
        parenthesized call reaches the same two P4 candidates,
        either through the rule or through the generic cascade
        below it, and the corpus is byte-identical either way. No
        test claims to pin that site, because no input has been
        found that separates the two routes.

        (Reviewers have twice read the paragraph above as "this
        test cannot fail". It can; it just cannot fail for that
        one reason.)
        """
        src = (
            "public class A\n{\n    void m()\n    {\n"
            "        theCollection.forEach((element.someLongMethod"
            "Name(firstArgument, secondArgument, thirdA)));\n"
            "    }\n}\n"
        ).encode()
        out = format_java.format_source(src)
        out = out.decode()
        call_line = next(
            line for line in out.split("\n")
            if "theCollection" in line
        )
        assert call_line.strip() == "theCollection.forEach(", out

    def test_parenthesized_block_lambda_keeps_its_carve_out(
        self,
    ) -> None:
        """Redundant parens must not cost the item-A carve-out.

        A block-bodied lambda argument is exempt from the
        arg-list fit check, because its body's widths are the
        body's own business. Testing that on the parenthesized
        node instead of the expression made a spare paren layer
        forfeit the exemption, so an over-long body line
        escalated the call and pushed the whole body a level
        deeper — the exact pathology the carve-out prevents.
        """
        long_literal = "a" * 80
        src = (
            "public class A\n{\n    void m()\n    {\n"
            "        relatedSources.forEach((("
            "relationKey, relatedSourceSet) -> {\n"
            f'            logger.log("{long_literal}");\n'
            "        }));\n"
            "    }\n}\n"
        ).encode()
        out = format_java.format_source(src)
        out = out.decode()
        assert "relatedSources.forEach(((" in out, out


class TestChainHeadNeverDangles:
    """A chain's receiver must not be stranded at end of line.

    The standards document makes dot-alignment the primary chain
    shape and the `p3_col` ladder the fallback "if the chain
    starts too far right for alignment to fit within 80
    characters". A declarator can move the chain left by breaking
    at `=` first, so the ladder is only correct once THAT has been
    tried:

        String statistic = MATCHED_COUNT          <- receiver alone
            .matchKey(key)
            .toString();

        String statistic
            = MATCHED_COUNT.matchKey(key)         <- head joins seg 1
                           .toString();
    """

    @staticmethod
    def _format(body: str) -> str:
        return _format_in_method(body)

    @staticmethod
    def _dangling_heads(text: str) -> list[str]:
        """Lines ending in a bare receiver, followed by a `.`."""
        lines = text.split("\n")
        return [
            lines[i] for i in range(len(lines) - 1)
            if lines[i + 1].lstrip().startswith(".")
            and re.search(r"[=(,]\s*[A-Za-z_][A-Za-z0-9_.]*\s*$",
                          lines[i])
        ]

    @pytest.mark.parametrize(
        "body",
        [
            "        String statistic = MATCHED_COUNT"
            ".matchKey(crossMatchKey.getMatchKey())"
            ".principle(crossMatchKey.getPrinciple()).toString();",
            "        java.sql.ResultSet tables = conn.getMetaData()"
            '.getTables(null, "public", "%", '
            'new String[] { "TABLE" });',
            # Taken from RecordReader as the corpus holds it: long
            # enough that the inline shape strands `CSVFormat
            # .Builder` and the tail's own argument escapes too.
            "        if (flag) {\n"
            "            CSVFormat csvFormat = CSVFormat.Builder"
            ".create(CSVFormat.DEFAULT).setHeader()"
            ".setSkipHeaderRecord(true).setIgnoreEmptyLines(true)"
            ".setTrim(true).setIgnoreSurroundingSpaces(true).get();\n"
            "        }",
        ],
    )
    def test_receiver_is_not_stranded(self, body: str) -> None:
        out = self._format(body)
        assert self._dangling_heads(out) == [], out

    def test_restraint_when_alignment_cannot_fit_either(
        self,
    ) -> None:
        """Breaking at `=` must not be spent for nothing.

        When the receiver is long enough that the chain ladders
        from the `=` column too, the inline shape is kept — the
        probe only wins when it actually buys alignment.
        """
        out = self._format(
            "        String value = "
            "theExtremelyLongReceiverIdentifierNameForThisTest"
            ".firstSegmentMethodNameHere()"
            ".secondSegmentMethodNameHere();"
        )
        assert "String value = theExtremelyLong" in out, out

    def test_short_chain_is_left_alone(self) -> None:
        """Nothing changes for a chain that already fits."""
        out = self._format("        String s = a.b().c();")
        assert "String s = a.b().c();" in out, out


class TestSoleArgumentWrapEscalation:
    """The "if an argument breaks, the list breaks" invariant
    must hold for a SINGLE argument too.

    The multi-argument cascade consults `p1_invalid_wrap` at its
    P1 commit check, and the nested-call rule rejects P1 when the
    sole argument is a bare call. The generic single-argument
    path consulted neither, so an argument of any other shape
    committed through P1 whenever its wrapped lines happened to
    fit — the exact partial break the flag exists to prevent.
    """

    @staticmethod
    def _format(body: str) -> str:
        return _format_in_method(body)

    @pytest.mark.parametrize(
        "body",
        [
            # Expression-bodied lambda whose body wraps.
            "        theCollection.forEach(element -> "
            "element.someLongMethodName(firstArgument, "
            "secondArgument, thirdArg));",
            # Ternary.
            "        theResultList.add(newBoundValue < 0L ? null "
            ": String.valueOf(newBoundValue, extraArgument));",
            # Cast whose operand wraps.
            "        theResultList.add((SomeVeryLongTypeName) "
            "buildTheThing(firstArgument, secondArgument, third));",
        ],
    )
    def test_wrapping_sole_argument_breaks_before_itself(
        self, body: str
    ) -> None:
        out = self._format(body)
        call_line = next(
            line for line in out.split("\n")
            if "(" in line and line.strip().startswith(
                ("theCollection", "theResultList")
            )
        )
        # The call line must carry NOTHING but the receiver, the
        # method name and the opening paren. Asserting only that
        # it ends with `(` is too weak to discriminate: in the
        # partial-break shape this test exists to reject, the
        # line ends with the INNER call's paren —
        # `theCollection.forEach(element -> element.check(`.
        assert re.fullmatch(
            r"[A-Za-z0-9_.]+\(", call_line.strip()
        ), (
            f"argument list stayed open on the call line: "
            f"{call_line!r}\n{out}"
        )

    def test_every_argument_after_a_multi_row_one_breaks(
        self,
    ) -> None:
        """Item 8's break is sticky, not one-argument-deep.

        Testing only the argument immediately before let a short
        argument land on its own line and then have the argument
        after THAT packed onto it — so the list showed one break
        and one pack, which is the partial shape the rule exists
        to prevent.
        """
        out = self._format(
            "        register(() -> {\n"
            "            doSomething();\n"
            "        }, firstValue, secondValue);"
        )
        tail = [
            line.strip() for line in out.split("\n")
            if "firstValue" in line or "secondValue" in line
        ]
        assert tail == ["firstValue,", "secondValue);"], out

    def test_parenthesized_binary_keeps_paren_alignment(
        self,
    ) -> None:
        """A spare paren must not cost spec C6 alignment.

        `single_arg_binary` decides whether the sole argument
        gets paren-aligned operator continuation. Testing it on
        the parenthesized node sent `log(("a" + x))` down the
        escalation path while `log("a" + x)` stayed aligned.
        """
        body = (
            '        logger.log({0}"the first part of it " '
            '+ theVariable + " and the second part"{1});'
        )
        for label, src in (
            ("bare", body.format("", "")),
            ("parenthesized", body.format("(", ")")),
        ):
            out = self._format(src)
            call_line = next(
                line for line in out.split("\n")
                if "logger.log" in line
            )
            # Paren-aligned means the argument STARTS on the call
            # line and its operators continue underneath. The
            # escalated shape would leave `logger.log(` alone on
            # the line. Not comparing the two outputs directly:
            # the extra paren legitimately shifts the alignment
            # column by one.
            assert not call_line.rstrip().endswith("("), (
                f"{label} form escalated instead of "
                f"paren-aligning\n{out}"
            )
            assert '"the first part of it "' in call_line, out

    def test_switch_expression_argument_still_uses_p1(self) -> None:
        """A switch expression owns its rows like a block.

        No corpus file passes a switch expression to a call at
        all, so nothing outside this test would catch the
        exemption being dropped — and without it the whole body
        escalates a level deeper.
        """
        out = self._format(
            "        map.put(switch (theKey) {\n"
            "            case ALPHA -> computeTheAlphaValue();\n"
            "            default -> computeTheDefaultValue();\n"
            "        });"
        )
        assert "map.put(switch (theKey) {" in out, out

    def test_row_owning_sole_argument_still_uses_p1(self) -> None:
        """A block-bodied lambda must NOT escalate.

        This is the shape the single-arg lambda fix exists to
        protect; `_arg_owns_its_rows` is what keeps it out of
        the escalation path.
        """
        out = self._format(
            "        this.performTest(() -> {\n"
            "            doSomethingUseful(alpha, beta);\n"
            "        });"
        )
        assert "performTest(() -> {" in out


class TestGroupInlineTags:
    """`{@tag …}` runs become one atomic token — when they fit."""

    def test_link_with_signature_is_one_token(self) -> None:
        words = "call to {@link Foo#bar(int, Map)} now".split()
        assert format_java._group_inline_tags(words, 60) == [
            "call", "to", "{@link Foo#bar(int, Map)}", "now",
        ]

    def test_nested_braces_close_by_depth(self) -> None:
        words = "see {@code {a, b}} here".split()
        assert format_java._group_inline_tags(words, 60) == [
            "see", "{@code {a, b}}", "here",
        ]

    def test_oversize_tag_is_left_split(self) -> None:
        """Grouping a tag wider than the budget would overflow the
        line, which no later tier could repair — so it stays split."""
        words = "x {@link Very#long(Signature, Here)} y".split()
        assert format_java._group_inline_tags(words, 12) == words

    def test_tag_spanning_two_words_is_joined(self) -> None:
        words = "a {@code x} b".split()
        assert format_java._group_inline_tags(words, 60) == [
            "a", "{@code x}", "b",
        ]

    def test_self_contained_tag_untouched(self) -> None:
        """Already one token, so depth never opens."""
        words = "a {@code} b".split()
        assert format_java._group_inline_tags(words, 60) == words

    def test_unterminated_tag_does_not_consume_rest(self) -> None:
        words = "a {@link Foo bar baz".split()
        assert format_java._group_inline_tags(words, 60) == words


class TestSplitsInlineTag:
    """Detect a `{@…}` opening on one line and closing on another."""

    @pytest.mark.parametrize(
        "lines, expected",
        [
            (["a {@link", "Foo} b"], True),
            (["a {@link Foo} b"], False),
            (["a", "b"], False),
            (["{@code {x,", "y}}"], True),
            (["plain", "{@link Foo} tail"], False),
            # Prose braces are not a tag: counting every brace
            # reported a split here and refused good candidates.
            (["the set {a,", "b} of things"], False),
            # A nested body closes where it REALLY closes —
            # canceling on the first `}` called these unsplit.
            (["{@code new int[]{1, 2}", "}"], True),
            (["{@code {a, b}", "tail}"], True),
            (["{@code Map<K, {V}>", "extra}"], True),
        ],
    )
    def test_detection(
        self, lines: list[str], expected: bool
    ) -> None:
        assert format_java._splits_inline_tag(lines) is expected


class TestMinRaggedLines:
    """Minimum-raggedness fill charges the LAST line too."""

    def test_equalizes_rather_than_packing(self) -> None:
        """Greedy packs 3/3/1 and strands a lone token; charging
        the last line's slack too spreads it 2/2/3 instead."""
        tokens = ["aaaa"] * 7
        assert format_java._greedy_fill(tokens, 14) == [
            "aaaa aaaa aaaa", "aaaa aaaa aaaa", "aaaa",
        ]
        assert format_java._min_ragged_lines(tokens, 14, 3) == [
            "aaaa aaaa", "aaaa aaaa", "aaaa aaaa aaaa",
        ]

    def test_uses_fewer_lines_when_they_suffice(self) -> None:
        """Balance never buys evenness at the cost of a line: six
        tokens fit two full lines, so two is the answer."""
        assert format_java._min_ragged_lines(["aaaa"] * 6, 14, 3) == [
            "aaaa aaaa aaaa", "aaaa aaaa aaaa",
        ]

    def test_respects_the_hard_cap(self) -> None:
        lines = format_java._min_ragged_lines(["aaaa"] * 7, 14, 3)
        assert all(len(line) <= 14 for line in lines)

    def test_never_exceeds_max_lines(self) -> None:
        lines = format_java._min_ragged_lines(["aaaa"] * 7, 14, 3)
        assert len(lines) <= 3

    def test_empty_input(self) -> None:
        assert format_java._min_ragged_lines([], 40, 3) == []

    def test_infeasible_returns_none(self) -> None:
        """Six 4-char tokens cannot be placed in one 14-char line."""
        assert (
            format_java._min_ragged_lines(["aaaa"] * 6, 14, 1)
            is None
        )

    def test_oversize_token_gets_its_own_line(self) -> None:
        """Per spec C1 the overflow is emitted and warned, not
        looped on — so a solution must still be produced."""
        tokens = ["short", "x" * 40, "tail"]
        lines = format_java._min_ragged_lines(tokens, 20, 3)
        assert lines is not None
        assert "x" * 40 in lines


class TestJavadocBalancedReflow:
    """0.7.0's layout is the FLOOR: the candidate is adopted only
    when it strictly improves, so this can never regress."""

    PREFIX = "     * "

    def _legacy(self, words: list[str]) -> list[str]:
        return format_java._balanced_reflow_words(
            words,
            format_java._MAX_LINE - len(self.PREFIX),
            only_when_orphaned=True,
        )

    def test_three_line_orphan_is_distributed(self) -> None:
        text = (
            "Returns the total number of milliseconds that elapsed "
            "from the moment this batch was first created until the "
            "point at which it was finally closed."
        )
        words = text.split()
        legacy = self._legacy(words)
        new = format_java._javadoc_balanced_reflow(
            words, self.PREFIX
        )
        assert len(legacy) == 3
        assert len(legacy[-1].split()) == 1        # the orphan
        assert new != legacy
        assert len(new) == 3                       # costs no line
        assert len(new[-1].split()) > 3            # orphan gone

    def test_split_inline_tag_is_joined(self) -> None:
        words = (
            "The identifier of the {@link SampleRequestHandler} "
            "that accepted this particular request."
        ).split()
        legacy = self._legacy(words)
        new = format_java._javadoc_balanced_reflow(
            words, self.PREFIX
        )
        assert format_java._splits_inline_tag(legacy)
        assert not format_java._splits_inline_tag(new)

    def test_paragraph_without_orphan_is_left_alone(self) -> None:
        """No orphan and no split tag means nothing to fix —
        rewriting it would churn a code base to buy nothing."""
        words = (
            "The number of milliseconds to sleep between checks on "
            "the locks required for tasks that have been postponed."
        ).split()
        assert format_java._javadoc_balanced_reflow(
            words, self.PREFIX
        ) == self._legacy(words)

    def test_never_costs_a_line(self) -> None:
        for text in (
            "Returns the total number of milliseconds that elapsed "
            "from the moment this batch was first created until the "
            "point at which it was finally closed.",
            "The identifier of the {@link SampleRequestHandler} "
            "that accepted this particular request.",
            "Indicates whether the pending request should be "
            "retried automatically after a transient failure has "
            "been detected by the surrounding retry policy.",
        ):
            words = text.split()
            new = format_java._javadoc_balanced_reflow(
                words, self.PREFIX
            )
            assert len(new) <= len(self._legacy(words))
            assert all(
                len(line)
                <= format_java._MAX_LINE - len(self.PREFIX)
                for line in new
            )

    def test_unstable_candidate_is_rejected(self) -> None:
        """A candidate that puts a long tag at the head of a line
        can change how the NEXT pass groups the paragraph, because
        `_emit_javadoc_block` splits there. Such a candidate is
        refused however good it looks."""
        words = (
            "Checks whether this element can be merged with other "
            "mergeable elements that are identical to it for a "
            "single call to "
            "{@link SampleHandler#handleElement(String, Map, int, "
            "Registry)} with an incrementally increased "
            "multiplicity."
        ).split()
        assert format_java._javadoc_balanced_reflow(
            words, self.PREFIX
        ) == self._legacy(words)

    def test_stability_check_sees_the_oscillation(self) -> None:
        """The rejected layout above really is unstable — replaying
        one pass over it does not reproduce it."""
        candidate = [
            "Checks whether this element can be merged with other",
            "mergeable elements that are identical to it for a",
            "single call to",
            "{@link SampleHandler#handleElement(String, Map, int, "
            "Registry)}",
            "with an incrementally increased multiplicity.",
        ]
        assert not format_java._javadoc_reflow_is_stable(
            candidate, self.PREFIX
        )


class TestJavadocReflowIsBoundary:
    """A candidate line that would end a prose run on the next pass.

    Mirrors both boundary mechanisms in `_emit_javadoc_block`. The
    `@`-block-tag case is the one that matters: modeling only the
    `{@`/`<` starters let reflow move a word like `@Override` to the
    head of a line, which the next pass read as structural and
    repacked around — output becoming a function of previous output.
    """

    @pytest.mark.parametrize(
        "line, expected",
        [
            ("{@link Foo} leads the line", True),
            ("<p>", True),
            ("<li>an item", True),
            ("@Override so the compiler can verify", True),
            ("@param name The thing", True),
            ("  an indent of its own is structural", True),
            ("", True),
            ("ordinary prose continues here", False),
            ("prose mentioning {@link Foo} mid-line", False),
            ("prose mentioning @Override mid-line", False),
        ],
    )
    def test_boundary(self, line: str, expected: bool) -> None:
        assert (
            format_java._javadoc_reflow_is_boundary(line) is expected
        )

    def test_agrees_with_the_prose_predicate(self) -> None:
        """Every non-prose line is a boundary, by construction."""
        for line in (
            "@since 1.0", "<ul>", "  hanging", "CSOFF: LineLength",
        ):
            assert not format_java._javadoc_is_prose_line(line)
            assert format_java._javadoc_reflow_is_boundary(line)


class TestTagDescriptionSkipsStabilityCheck:
    """`@param`/`@return`/`@throws` descriptions are re-flattened by
    their own handler rather than split at `{@`/`<`/`@`, so the
    prose-path stability check does not apply to them."""

    PREFIX = "     *                  "

    WORDS = (
        "The principle to filter on which can be <code>null</code> "
        "to indicate only the counts not associated with a specific "
        "principle should be included, or <code>\"*\"</code> to "
        "indicate no filtering, or a specific principle."
    ).split()

    def test_skip_changes_the_outcome(self) -> None:
        """Guards the flag: with the check applied this candidate is
        refused, so the two calls must differ."""
        with_skip = format_java._javadoc_balanced_reflow(
            self.WORDS, self.PREFIX, splits_at_boundaries=False
        )
        with_check = format_java._javadoc_balanced_reflow(
            self.WORDS, self.PREFIX, splits_at_boundaries=True
        )
        assert with_skip != with_check

    def test_skip_still_respects_the_floor(self) -> None:
        """Skipping the stability check does not skip the floor: no
        extra line, nothing over budget."""
        max_content = format_java._MAX_LINE - len(self.PREFIX)
        legacy = format_java._balanced_reflow_words(
            self.WORDS, max_content, only_when_orphaned=True
        )
        result = format_java._javadoc_balanced_reflow(
            self.WORDS, self.PREFIX, splits_at_boundaries=False
        )
        assert len(result) <= len(legacy)
        assert all(len(line) <= max_content for line in result)
        assert sorted(" ".join(result).split()) == sorted(self.WORDS)


class TestLaterDeclaratorSuffixReserve:
    """A declarator must pay for everything still to be written.

    A non-last declarator is followed by `, name` for each
    declarator still to come, and only then the `;`. The reserve
    charges those names — and their C-style array dimensions, which
    a `name` field does not include:

        int a = call(arg), b[];

    writes `, b[]` but the name is `b`, so charging the name alone
    left two columns unpaid and the statement committed at 79 to
    reach disk at 81. An advisory caught it, which is the emit-and-
    warn contract working, but the reserve exists to make that
    unnecessary.

    A later declarator carrying its own INITIALIZER is still
    under-charged; that gap is documented at the emitter and is not
    fixable the same way, because an initializer's width is not a
    function of the AST the way an identifier's is.
    """

    @staticmethod
    def _widest(body: str) -> int:
        out = _format_in_method(body)
        return max(len(line) for line in out.split("\n"))

    @pytest.mark.parametrize("pad", range(30, 46))
    def test_array_dimensions_are_charged(self, pad: int) -> None:
        """No width of the first name may push the line past 80."""
        body = (
            "        int %s = someMethodCall(argument), b[];"
            % ("x" * pad)
        )
        assert self._widest(body) <= 80, body

    def test_multi_dimensional_too(self) -> None:
        body = (
            "        int %s = someMethodCall(argument), b[][];"
            % ("x" * 34)
        )
        assert self._widest(body) <= 80, body

    def test_plain_later_declarator_still_fits(self) -> None:
        """The charge must not over-reserve and wrap needlessly."""
        out = _format_in_method("        int a = f(), b;")
        assert "int a = f(), b;" in out, out


class TestDeclarationSemicolonReserve:
    """A declaration's value must wrap knowing a `;` follows it.

    The declarator cascade's own tier checks always added `+ 1` for
    the semicolon, but those only choose between shapes — the
    value's INTERNAL wrap engine saw only `tail_reserve`, packed to
    exactly 80, and the `;` landed in column 81. The result was
    idempotent, so it survived every reformat and silently turned
    compliant source non-compliant.
    """

    def _format(self, body: str) -> list[str]:
        src = (
            "public class T\n{\n    void t()\n    {\n"
            + body
            + "\n    }\n}\n"
        ).encode()
        out = format_java.format_source(src, warnings_out=[])
        return out.decode().split("\n")

    def test_semicolon_does_not_land_in_column_81(self) -> None:
        lines = self._format(
            "        String fromStatic = SpecifiedOption"
            ".sourceDescriptor(COMMAND_LINE, CONFIG, \"--config\");"
        )
        assert all(len(line) <= 80 for line in lines), [
            (len(x), x) for x in lines if len(x) > 80
        ]

    def test_still_reports_a_value_with_no_split_point(
        self,
    ) -> None:
        """The reserve fixes off-by-one overflow, not impossibility.
        A single over-long token must still emit-and-warn — and the
        warning must be the declarator's own, not any warning from
        anywhere in the file."""
        warnings: list[object] = []
        src = (
            "public class T\n{\n    void t()\n    {\n"
            "        String single = "
            "ThisIsOneExtremelyLongAtomicIdentifierThatCannot"
            "BeSplitAnywhereAtAllEver;\n    }\n}\n"
        ).encode()
        format_java.format_source(src, warnings_out=warnings)
        assert len(warnings) == 1
        message = str(
            getattr(warnings[0], "message", warnings[0])
        )
        assert "variable declarator" in message
        # 87 is the real on-disk width. It used to report 86: the
        # de-duplication kept the declarator-level advisory, which
        # had measured before the `;` was written. The de-duplication now
        # carries the larger width across, so the number an adopter
        # reads matches what checkstyle sees.
        assert "max line width 87" in message

    def test_array_rhs_also_reserves_the_semicolon(self) -> None:
        """`_emit_variable_declarator_with_array_rhs` runs its own
        cascade and returns before the four sites above, so it needs
        the reserve independently. Without it this emits an
        81-character line, and the result is idempotent."""
        src = (
            "class T\n{\n    private static final String[] NAME = "
            "new String[] { \"e0zzzzzz\", \"e1zzzzzz\" };\n}\n"
        ).encode()
        warnings: list[object] = []
        out = format_java.format_source(src, warnings_out=warnings)
        lines = out.decode().split("\n")
        assert all(len(line) <= 80 for line in lines), [
            (len(x), x) for x in lines if len(x) > 80
        ]
        assert not warnings


class TestReceiverReserveIgnoresArgumentLayout:
    """The reserve a chain receiver wraps against must not depend on
    how the trailing call's arguments were laid out in source.

    It used to be `1 + len(name) + len(FIRST SOURCE LINE of args)`,
    so `.append(\\n    x)` reserved 8 while `.append(x)` reserved 21.
    The formatter mapped each layout onto the other and a
    declaration alternated between them forever — a true two-cycle,
    not merely a second pass.

    Note these two inputs are both fixed points at the pre-fix
    baseline AND produce identical output there: the shapes only
    diverge once the receiver sits close to the margin, which
    reserving the declaration semicolon is what pushed it into. So
    this class guards the reserve computation, and goes red when
    that computation alone is reverted — not when the whole release
    is.
    """

    WRAPPED = (
        "public class T\n{\n    void t()\n    {\n        if (x)\n"
        "        {\n            StringBuilder errorMessage\n"
        "                = new StringBuilder(\n"
        "                    \"Invalid message consumer specified: \""
        ").append(\n                        consumerType);\n"
        "        }\n    }\n}\n"
    )
    INLINE = (
        "public class T\n{\n    void t()\n    {\n        if (x)\n"
        "        {\n            StringBuilder errorMessage = "
        "new StringBuilder(\n"
        "                \"Invalid message consumer specified: \""
        ").append(consumerType);\n        }\n    }\n}\n"
    )

    def test_both_layouts_reach_the_same_output(self) -> None:
        a = format_java.format_source(
            self.WRAPPED.encode(), warnings_out=[]
        )
        b = format_java.format_source(
            self.INLINE.encode(), warnings_out=[]
        )
        assert a == b

    def test_each_layout_is_a_fixed_point_after_one_pass(
        self,
    ) -> None:
        for text in (self.WRAPPED, self.INLINE):
            once = format_java.format_source(
                text.encode(), warnings_out=[]
            )
            twice = format_java.format_source(
                once, warnings_out=[]
            )
            assert once == twice


class TestSecondPassConvergence:
    """Two shapes that only settled on a SECOND format.

    Both were decisions that read source layout the formatter then
    rewrote, so pass 1 answered from the author's layout and pass 2
    answered from pass 1's output. Neither fix changes the fixed
    point — they reach it one pass sooner.
    """

    def _passes(self, body: str, n: int = 3) -> list[bytes]:
        out = [body.encode()]
        for _ in range(n):
            out.append(
                format_java.format_source(
                    out[-1], warnings_out=[]
                )
            )
        return out[1:]

    _FIXTURES = _TESTS_DIR / "fixtures"

    @property
    def FOR_HEADER(self) -> str:
        """Read from the fixture so the two cannot drift apart."""
        return (
            self._FIXTURES
            / "condition_wrap"
            / "12_for_clause_wrap_escalates_whole_header"
            / "input.java"
        ).read_text()

    @property
    def WRAPPED_CONDITION(self) -> str:
        return (
            self._FIXTURES
            / "need_braces"
            / "23_wrapped_source_condition_still_collapses"
            / "input.java"
        ).read_text()

    def test_for_header_converges_on_the_first_pass(self) -> None:
        first, second, third = self._passes(self.FOR_HEADER)
        assert first == second == third

    def test_for_clause_wrap_breaks_the_whole_header(self) -> None:
        """Not the partial break the Anti-pattern section forbids —
        two clauses packed and one stranded beneath."""
        text = self._passes(self.FOR_HEADER)[0].decode()
        assert "line != null;\n" in text
        assert "; line\n" not in text

    def test_wrapped_condition_converges_on_the_first_pass(
        self,
    ) -> None:
        first, second, third = self._passes(self.WRAPPED_CONDITION)
        assert first == second == third

    def test_wrapped_condition_still_collapses_to_tier_1(
        self,
    ) -> None:
        """The emitter collapses the condition to one row regardless,
        so declining Tier 1 because the SOURCE spanned rows only
        deferred the collapse to the next pass."""
        text = self._passes(self.WRAPPED_CONDITION)[0].decode()
        assert (
            "if (obj == null || this.getClass() != obj.getClass()) "
            "return false;" in text
        )


class TestFieldAccessCommitAndWarn:
    """`_emit_field_access` must advise on every terminal commit.

    It has three: a named receiver with no break point, a broken form
    reverted to inline because breaking bought nothing, and the
    broken form itself. The third was silent — when breaking before
    the dot NARROWS the line without getting it under the limit
    (an unbreakable receiver already over 80 on its own), the
    revert branch's condition is false and the function fell off the
    end with an over-long line committed and no warning.
    """

    def _warn_and_widths(self, body: str):
        src = (
            "public class T\n{\n" + body + "\n}\n"
        ).encode()
        warnings: list[object] = []
        out = format_java.format_source(src, warnings_out=warnings)
        text = out.decode()
        return warnings, [
            len(line) for line in text.split("\n") if len(line) > 80
        ]

    def test_break_that_narrows_but_still_overflows_warns(
        self,
    ) -> None:
        """The receiver is a single unbreakable call wider than 80,
        so breaking the dot trims only the trailing `.someField`."""
        warnings, over = self._warn_and_widths(
            "    int u()\n    {\n        return "
            "extremelyLongUnbreakableXMethodCallThatAloneExceeds"
            "EightyColumnsXXXXXXXXX().someField;\n    }"
        )
        assert over, "expected this shape to still overflow"
        assert warnings, (
            "an over-long committed line must not ship silently"
        )

    def test_every_overflow_is_accounted_for(self) -> None:
        """Two independent overflowing field accesses, in different
        enclosing constructs, must both be reported."""
        warnings, over = self._warn_and_widths(
            "    void t()\n    {\n        consume("
            "extremelyLongUnbreakableXMethodCallThatAloneExceeds"
            "EightyColumnsXXXXXXXX().someField);\n    }\n\n"
            "    int u()\n    {\n        return "
            "extremelyLongUnbreakableXMethodCallThatAloneExceeds"
            "EightyColumnsXXXXXXXXX().someField;\n    }"
        )
        assert len(over) == 2
        # A bare `>=` would let a duplicate advisory on one line
        # stand in for a missing one on the other, which is the
        # exact failure this test exists to catch. Pair them up
        # instead: every overflowing line must have an advisory
        # reporting ITS width, which also pins that neither is
        # under-reported.
        assert len(warnings) == 2, warnings
        assert sorted(w.width for w in warnings) == sorted(over), (
            warnings, over
        )
        assert len({w.line for w in warnings}) == 2, warnings

    def test_fitting_field_access_stays_quiet(self) -> None:
        """The advisory is a no-op when the commit fits, so an
        ordinary field access must not generate noise."""
        warnings, over = self._warn_and_widths(
            "    int u()\n    {\n        return getThing().field;"
            "\n    }"
        )
        assert not over
        assert not warnings


class TestLineLengthExemptMatchesCheckstyle:
    """`_line_length_exempt` must agree with checkstyle, warts and all.

    The point of the check is to answer "will the build skip this
    line". Checkstyle asks a regex of the rendered text, so matching
    its coarseness is correctness: a check that were more precise
    would make the formatter advise about lines the build ignores,
    which is the noise the exemption exists to remove.

    Reviewers have read the coarseness as a defect, so the agreement
    is pinned here rather than argued in prose.
    """

    # Verbatim from `checkstyle/senzing-checkstyle.xml`'s
    # `LineLength` / `ignorePattern`.
    CHECKSTYLE_PATTERN = (
        r"^package.*|^import.*|a href|href|http://|https://"
        r"|@snippet|static final.*<.*>"
    )

    LINES = (
        "    private static final Map<String, Integer> M = f();",
        "    private static final int N = 1;",
        '        log("static final" + " and <this>");',
        "        // static final Foo<Bar> in a comment",
        "    static final List<String> xs;",
        "    int x = 1; // nothing special",
        "package com.senzing.example;",
        "import java.util.Map;",
        "    // see <a href=\"https://example.com/x\">docs</a>",
        "     * {@snippet lang=java :",
        "        String s = \"a package. and an import.\";",
        # The anchored alternatives do not require a trailing
        # space, so these match for checkstyle and must match here.
        "packageFoo().thatIsVeryLongIndeed();",
        "importantFlag = computeSomethingRatherLongWinded();",
        "package;",
    )

    # The config's last alternative (a row whose overflow is a trailing
    # `//` comment) needs a variable-width lookbehind, which Python's
    # `re` lacks, so `_line_length_exempt` matches it structurally.
    # These expectations were produced by running the config's full
    # pattern through Java 21's `java.util.regex`, as checkstyle does.
    TRAILING_COMMENT_ROWS = (
        ("    int x = 1; // nothing special", True),
        ("        foo(a);  // a comment that runs well past the eighty "
         "column limit ok", True),
        ("        // only a comment that runs well past the eighty column "
         "limit for sure", False),
        ('        String s = "http//x // not a comment"; // trailing '
         "comment text long enough", True),
        ("        x = 1; /* c */ // trailing comment text that is long "
         "enough to overflow", False),
        ("        " + "a" * 73 + "; // c", False),
        ("        " + "a" * 71 + "; // c", True),
        ("        char c = '\"'; // a quote char then a trailing comment "
         "that is long", True),
        ('        String s = "a \\" b"; x(); // escaped quote inside a '
         "literal then comment", True),
        ("        x = y;// no space before the comment marker so not "
         "exempt even if long", False),
        ("     * javadoc row // with slashes that is long enough to pass "
         "eighty columns", False),
    )

    def test_agrees_with_the_checkstyle_pattern(self) -> None:
        pattern = re.compile(self.CHECKSTYLE_PATTERN)
        trailing = dict(self.TRAILING_COMMENT_ROWS)
        for line in self.LINES:
            expected = bool(pattern.search(line)) or trailing.get(line, False)
            assert format_java._line_length_exempt(line) is expected, line

    def test_trailing_comment_alternative(self) -> None:
        for line, expected in self.TRAILING_COMMENT_ROWS:
            assert format_java._line_length_exempt(line) is expected, line

    def test_pattern_is_still_the_one_in_the_config(self) -> None:
        """Fails if the checkstyle config's `ignorePattern` drifts
        away from the copy asserted above."""
        config = _REPO_ROOT / "checkstyle" / "senzing-checkstyle.xml"
        if not config.exists():          # standalone clone
            pytest.skip(f"checkstyle config not found: {config}")
        text = config.read_text()
        expected = self.CHECKSTYLE_PATTERN.replace("<", "&lt;")
        expected = expected.replace(">", "&gt;")
        assert expected in text, (
            "checkstyle ignorePattern no longer matches the copy in "
            "this test; reconcile `_line_length_exempt` with it"
        )


class TestSnapshotRestoreCoversSpeculationFlags:
    """`snapshot()`/`restore()` must carry the speculation flags.

    Several wrap tiers set a flag and rely on `restore()` to undo it
    when their candidate is rejected — `emit_p2b_packed` with
    `_arg_list_p4_fired`, and `_emit_variable_declarator`'s Step 3
    with `_anchor_escaped`. Both have been read as unguarded
    mutations four separate times in review, because the assignment
    is visible at the tier while the guarantee lives in `Emitter`.

    Pinning it here so the question is answered by the suite rather
    than re-litigated. If a flag is ever added to the emitter and
    left out of the snapshot tuple, the tier that sets it will leak
    across a rejected candidate — and this test will say so.
    """

    def _roundtrip(self, **mutations: bool) -> dict:
        emitter = format_java.Emitter()
        for name in mutations:
            setattr(emitter, name, False)
        snap = emitter.snapshot()
        for name, value in mutations.items():
            setattr(emitter, name, value)
        emitter.restore(snap)
        return {n: getattr(emitter, n) for n in mutations}

    def test_arg_list_p4_fired_is_restored(self) -> None:
        assert self._roundtrip(_arg_list_p4_fired=True) == {
            "_arg_list_p4_fired": False
        }

    def test_anchor_escaped_is_restored(self) -> None:
        assert self._roundtrip(_anchor_escaped=True) == {
            "_anchor_escaped": False
        }

    # Scope note: this walks the slots that hold a `bool` at
    # construction. A speculation flag introduced as `None` or as
    # an int would be skipped silently rather than failing here.
    # Every such flag so far is a bool, and widening the check
    # would mean guessing which non-bool slots are speculation
    # state and which are buffers — so the narrow version is kept
    # and its limit written down.
    def test_every_bool_slot_survives_a_roundtrip(self) -> None:
        """Catches a NEW flag added to `__slots__` but not to the
        snapshot tuple — the failure mode the two cases above are
        specific instances of."""
        emitter = format_java.Emitter()
        flags = [
            name for name in format_java.Emitter.__slots__
            if isinstance(getattr(emitter, name, None), bool)
        ]
        assert flags, "expected at least one boolean emitter flag"
        for name in flags:
            setattr(emitter, name, False)
        snap = emitter.snapshot()
        for name in flags:
            setattr(emitter, name, True)
        emitter.restore(snap)
        leaked = [n for n in flags if getattr(emitter, n) is not False]
        assert not leaked, (
            f"flags set during a speculative emit and NOT undone by "
            f"restore(): {leaked}"
        )


class TestAdvisoryWidthPatchGuard:
    """The de-duplication carries the larger width onto the kept
    advisory by substituting the phrase it originally wrote.

    That substitution is guarded: it is applied only if it actually
    changed the message. On real input the guard never fires —
    every patch a corpus run makes is a real change — so it is
    exercised here rather than left as an untested branch,
    because an untested safety net is one nobody can tell is
    still wired up. The count is deliberately not quoted: it
    drifts with the corpus, and the CHANGELOG is where measured
    figures belong.
    """

    @staticmethod
    def _fire_over(seeded_message: str, seeded_width: int):
        """Drive the real de-duplication path and return the kept warning.

        Builds an emitter holding one advisory, puts a 90-column
        line in front of it, and calls
        `_fire_wrap_overflow_advisory` over a node whose line
        range contains that advisory — which is the situation the
        de-duplication exists for. The widening branch is taken
        because 90 exceeds the seeded width.
        """
        emitter = format_java.Emitter()
        emitter.warnings.append(
            format_java.FormatterWarning(
                line=1, column=1,
                message=seeded_message,
                width=seeded_width,
            )
        )
        emitter.write("x" * 90)
        tree = format_java.parse_source(b"class A { void m() { } }")
        format_java._fire_wrap_overflow_advisory(
            emitter, tree.root_node, 0, "argument list"
        )
        assert len(emitter.warnings) == 1, (
            "de-duplication must keep exactly one advisory"
        )
        return emitter.warnings[0]

    def test_coherent_warning_is_patched(self) -> None:
        kept = self._fire_over(
            "x wrap could not fit within 80 chars "
            "(max line width 86). Fix it.",
            86,
        )
        assert kept.width == 90
        assert "max line width 90" in kept.message
        assert "max line width 86" not in kept.message

    def test_inconsistent_warning_is_left_alone(self) -> None:
        """If `width` and `message` ever disagree, the phrase is not
        found and the message must be left as-is rather than
        half-corrected."""
        original = (
            "x wrap could not fit within 80 chars "
            "(max line width 99). Fix it."
        )
        kept = self._fire_over(original, 86)
        assert kept.message == original, (
            "an inconsistent warning must be left intact, not part "
            "rewritten"
        )
        assert kept.width == 86, (
            "width must not advance while the message still names "
            "the old number — the pair has to stay coherent"
        )

    def test_phrase_occurs_once_so_count_is_safe(self) -> None:
        """`count=1` is only meaningful if the phrase is unique in a
        real message — otherwise a remedy mentioning it could be
        rewritten too."""
        warnings: list[object] = []
        src = (
            "public class T\n{\n    void t()\n    {\n"
            "        String single = "
            "ThisIsOneExtremelyLongAtomicIdentifierThatCannot"
            "BeSplitAnywhereAtAllEver;\n    }\n}\n"
        ).encode()
        format_java.format_source(src, warnings_out=warnings)
        assert warnings
        message = str(getattr(warnings[0], "message", warnings[0]))
        assert message.count("max line width") == 1


class TestArrayInitializerComments:
    """A comment among array elements is PLACED, not refused.

    tree-sitter makes a comment a NAMED child, so it arrives as an
    element and gets a separator on each side. A block comment
    yielded `{ /* a */, "x" }` — a stray comma — and a `//` comment
    swallowed every element after it plus the closing brace. Both
    failed to compile, verified with the Java compiler.

    0.6.0 escaped the multi-row case by replaying the array from
    source; 0.7.0 retired that path for an alignment defect and
    removed the protection with it, then refused the file outright.
    Refusing is safe but silently stops formatting the whole file
    for one commented array, so the comments are now placed: one
    element per line, each comment kept where the developer put it.

    One per line is forced rather than preferred — a `//` comment
    runs to end of line, so anything after it on that line would be
    swallowed.
    """

    @staticmethod
    def _fmt(body: str) -> str:
        return _format_in_method(body, "void t()", "T")

    @staticmethod
    def _rows_inside_braces(text: str) -> list[str]:
        """The emitted rows between the initializer's `{` and its
        closing `};`, stripped.

        Taken positionally rather than by filtering out lines that
        look like scaffolding: the first attempt did the latter and
        could not tell `String[] a = new String[] {` from an
        element row.
        """
        lines = text.split("\n")
        start = next(
            i for i, line in enumerate(lines)
            if line.rstrip().endswith("{")
            and ("=" in line or "[]" in line)
        )
        end = next(
            i for i in range(start + 1, len(lines))
            if lines[i].strip() == "};"
        )
        return [
            line.strip() for line in lines[start + 1:end]
            if line.strip()
        ]

    # Each case pairs a source shape with the rows expected inside
    # the braces, so a regression that merely keeps the file
    # compiling while moving a comment onto the wrong element still
    # fails.
    CASES = [
        (
            "trailing line comments",
            '        String[] a = { "x", // first\n'
            '                       "y"  // second\n'
            "                     };",
            ['"x",  // first', '"y"  // second'],
        ),
        (
            "leading block comment belongs to the NEXT element",
            "        int[] b = new int[] { 1, /* two */ 2, 3 };",
            ["1,", "/* two */ 2,", "3"],
        ),
        (
            "leading block comment on the first element",
            '        String[] a = new String[] { /* a */ "x", "y" };',
            ['/* a */ "x",', '"y"'],
        ),
        (
            "trailing block comment on the last element",
            '        String[] a = { "x", "y" /* last */ };',
            ['"x",', '"y"  /* last */'],
        ),
        (
            "comment that had a row of its own keeps one",
            "        String[] a = {\n"
            "            // the first group\n"
            '            "x",\n'
            '            "y"\n'
            "        };",
            ["// the first group", '"x",', '"y"'],
        ),
        (
            "empty initializer holding only a comment",
            "        int[] a = { /* c */ };",
            ["/* c */"],
        ),
        # The position the first version of this test set dropped.
        # A trailing block comment on a NON-last element is the only
        # place the row-only rule misattributed: it shifted each
        # comment forward onto the element after it. The last
        # element cannot show this, because there is no element
        # after it to shift onto.
        (
            "trailing block comments on non-last elements",
            "        int[] a = { 1 /* one */, 2 /* two */, 3 };",
            ["1,  /* one */", "2,  /* two */", "3"],
        ),
        # Two comments annotating DIFFERENT elements, which the
        # row-only rule merged onto one element irrecoverably.
        (
            "a trailing and a leading comment between two elements",
            "        int[] a = { 1 /* t1 */, /* l3 */ 2 };",
            ["1,  /* t1 */", "/* l3 */ 2"],
        ),
        # A block comment spanning rows cannot ride on another
        # line: `Emitter.write` rejects embedded newlines, and that
        # `ValueError` surfaced as `PARSE ERROR` with exit 1 — a
        # worse outcome than the refusal this replaced, on valid
        # Java. It takes its own rows, verbatim.
        (
            "multi-row block comment",
            "        int[] a = { 1, /* aaa\n"
            "                       bbb */\n"
            "            2 };",
            ["1,", "/* aaa", "bbb */", "2"],
        ),
    ]

    @pytest.mark.parametrize(
        "body,expected",
        [(body, expected) for _, body, expected in CASES],
        ids=[name for name, _, _ in CASES],
    )
    def test_comment_placement(
        self, body: str, expected: list[str]
    ) -> None:
        out = self._fmt(body)
        assert self._rows_inside_braces(out) == expected, out

    @pytest.mark.parametrize(
        "body", [body for _, body, _ in CASES],
        ids=[name for name, _, _ in CASES],
    )
    def test_no_comment_is_lost(self, body: str) -> None:
        """Every comment in the input survives to the output.

        The original defect did not drop comments, it corrupted the
        code around them; this pins the other half.

        `re.DOTALL` matters: without it `.` does not match a
        newline, so a multi-row block comment matched NOTHING and
        this test passed over that case without checking it —
        the one case most likely to lose text. Comparison is on
        whitespace-normalized text because the formatter
        re-indents a block comment's continuation rows.
        """
        def _flat(text: str) -> str:
            return " ".join(text.split())

        out = _flat(self._fmt(body))
        tokens = re.findall(
            r"//[^\n]*|/\*.*?\*/", body, re.DOTALL
        )
        assert tokens, body
        for token in tokens:
            assert _flat(token) in out, (token, out)

    @pytest.mark.parametrize(
        "body", [body for _, body, _ in CASES],
        ids=[name for name, _, _ in CASES],
    )
    def test_output_parses_without_error_nodes(
        self, body: str
    ) -> None:
        """A proxy for "it compiles".

        The shapes in `CASES` were also compiled with the Java
        compiler on JDK 21 and executed, and each printed the same array as the source it
        came from. That cannot run in the unit suite, so the parse
        check stands in for it here.
        """
        tree = format_java.parse_source(self._fmt(body).encode())
        stack = [tree.root_node]
        while stack:
            node = stack.pop()
            assert node.type != "ERROR", self._fmt(body)
            assert not node.is_missing, self._fmt(body)
            stack.extend(node.children)

    @pytest.mark.parametrize(
        "body", [body for _, body, _ in CASES],
        ids=[name for name, _, _ in CASES],
    )
    def test_idempotent(self, body: str) -> None:
        once = self._fmt(body)
        twice = format_java.format_source(
            once.encode(), warnings_out=[]
        ).decode()
        assert twice == once, once

    def test_nested_initializer_comment_stays_inside(self) -> None:
        """Only the initializer that owns the comment changes
        shape; its sibling keeps the ordinary inline form."""
        out = self._fmt(
            "        int[][] a = { { 1, // why\n 2 }, { 3 } };"
        )
        assert "1,  // why" in out, out
        assert "{ 3 }" in out, out

    def test_comment_outside_the_braces_still_formats(self) -> None:
        """A comment on the statement above, or inside a nested
        expression that owns its own emitter, is untouched."""
        out = _format_in_method(
            "        // leading comment is fine\n"
            '        String[] a = new String[] { "x", "y" };',
            "void t()",
            "T",
        )
        assert "// leading comment is fine" in out
        assert '{ "x", "y" }' in out

    @pytest.mark.parametrize(
        "body",
        (
            "int[] a = {};",
            "int[][] a = { { 1, 2 }, { 3, 4 } };",
        ),
    )
    def test_uncommented_forms_are_untouched(
        self, body: str
    ) -> None:
        """The comment path must not capture ordinary arrays."""
        out = self._fmt("        " + body)
        assert body in out, out


class TestCatchHeaderComments:
    """A comment in a catch header is refused, not mangled.

    Three positions, all previously mishandled:

    - INSIDE the union, where comments are named children of
      `catch_type` and so were given `" | "` separators on both
      sides — emitting `catch (A | /* why */ | B e)`, which the Java compiler
      rejects with "illegal start of type". The formatter was
      turning compiling source into source that does not compile.
    - BEFORE the parameter, a sibling of `catch_formal_parameter`
      that `_emit_catch_clause` never looked at. Dropped.
    - AFTER the types, a child of `catch_formal_parameter` where
      only `catch_type` and the name are emitted. Dropped.

    Handling some positions and not others leaves the other holes,
    so all of them raise.
    """

    HEADERS = (
        "catch (IllegalStateException /* in */ | java.io.IOException e)",
        "catch (/* lead */ IllegalStateException | java.io.IOException e)",
        "catch (IllegalStateException | java.io.IOException /* t */ e)",
        "catch (IllegalStateException // why\n        | java.io.IOException e)",
        "catch (IllegalStateException /* a */ | java.io.IOException /* b */ e)",
        # Single-type headers reach the refusal too, and they are
        # the ones adopters are most likely to have: before 0.7.0
        # these formatted "successfully" while silently deleting
        # the comment, so this is the case where the refusal is a
        # visible change rather than a rescue from broken output.
        "catch (Exception /* ignored */ e)",
        "catch (/* lead */ Exception e)",
    )

    def _fmt(self, header: str) -> str:
        src = (
            "public class T\n{\n    void t()\n    {\n"
            "        try { risky(); }\n        " + header +
            " { }\n    }\n}\n"
        ).encode()
        return format_java.format_source(src, warnings_out=[]).decode()

    @pytest.mark.parametrize("header", HEADERS)
    def test_every_comment_position_is_refused(
        self, header: str
    ) -> None:
        with pytest.raises(NotImplementedError, match="catch header"):
            self._fmt(header)

    def test_uncommented_multi_catch_still_formats(self) -> None:
        """The refusal must be narrow — an ordinary union is
        unaffected."""
        text = self._fmt(
            "catch (IllegalStateException | java.io.IOException e)"
        )
        header = next(
            line for line in text.split("\n")
            if "catch (" in line
        )
        assert header.count("|") == 1, header
        assert "IllegalStateException" in header

    def test_comment_in_the_catch_body_is_not_refused(self) -> None:
        """Only the header is refused; a comment among the body's
        statements is an ordinary statement comment."""
        src = (
            "public class T\n{\n    void t()\n    {\n"
            "        try { risky(); }\n"
            "        catch (IllegalStateException e) {\n"
            "            // ordinary\n            handle(e);\n"
            "        }\n    }\n}\n"
        ).encode()
        out = format_java.format_source(src, warnings_out=[]).decode()
        assert "// ordinary" in out


class TestCommentLossGuard:
    """`format_source` refuses to return output that lost comment
    words, whatever emitter dropped them.

    Before 0.8.0, comments in control-statement headers and between
    method-chain segments were silently deleted; the guard is the
    backstop for any position still unhandled.
    """

    _SRC = (
        "public class T\n{\n    void t()\n    {\n"
        "        run(); // keep these words\n"
        "    }\n}\n"
    ).encode()

    def test_dropped_comment_raises(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """An emitter that drops a comment trips the guard."""
        monkeypatch.setitem(
            format_java._NODE_EMITTERS,
            "line_comment",
            lambda emitter, source, node: None,
        )
        with pytest.raises(
            format_java.CommentLossError, match="'keep'"
        ):
            format_java.format_source(self._SRC)

    def test_reflow_is_not_loss(self) -> None:
        """Re-flowing a long comment changes only whitespace and
        markers, so the words survive and nothing is raised."""
        words = " ".join(["word"] * 30)
        src = (
            "public class T\n{\n    void t()\n    {\n"
            f"        // {words}\n"
            "        run();\n    }\n}\n"
        ).encode()
        out = format_java.format_source(src).decode()
        assert out.count("word") == 30

    def test_comment_between_else_and_branch_is_refused(self) -> None:
        src = (
            "public class T\n{\n    void t(boolean a)\n    {\n"
            "        if (a) {\n            x();\n        } else // why\n"
            "        {\n            y();\n        }\n    }\n}\n"
        ).encode()
        with pytest.raises(NotImplementedError, match="`else`"):
            format_java.format_source(src)

    def test_comment_before_single_call_dot_is_refused(self) -> None:
        src = (
            "public class T\n{\n    void t()\n    {\n"
            "        receiver // why\n            .run();\n"
            "    }\n}\n"
        ).encode()
        with pytest.raises(NotImplementedError, match="receiver"):
            format_java.format_source(src)


class TestDeclarationMatchesAssignmentTwin:
    """`Type x = RHS` and its bare twin `x = RHS` must settle on
    the same shape.

    `_emit_assignment_expression` has carried a comment asserting
    this since 0.6.0, and it was false the whole time: the
    declarator's Step 1 required the value on ONE line, so any
    value that wrapped internally fell through to break-at-`=`,
    while the assignment's Step 1 accepted a multi-row value whose
    rows all fit and kept it inline.

        Object cachedEntity                     <- declaration
            = engine.getNativeApi().getEntityByRecordId(ds, id);

        this.cachedEntity = engine.getNativeApi()   <- assignment
                                  .getEntityByRecordId(ds, id);

    The declarator now admits the same multi-row value, guarded on
    the value having kept its clean shape — see
    `TestInlineValueGuardedAgainstLadder` for why that guard is
    load-bearing rather than belt-and-braces.
    """

    @staticmethod
    def _format(body: str) -> str:
        return _format_in_method(
            body,
            "void m(SzEngine engine, String dataSource,\n"
            "           String recordId, long startTime)",
        )

    # Each case pairs a declaration with the bare assignment that
    # differs only in whether the left side carries a type. The
    # left-hand sides are the same width, so the two emissions
    # start the value at the same column and any difference in
    # shape is a real divergence rather than an artifact of width.
    TWINS = [
        # Method chain — the shape that motivated the item.
        (
            "        Object cachedEntity = engine.getNativeApi()"
            ".getEntityByRecordId(dataSource, recordId);",
            "        this.cachedEntityAB = engine.getNativeApi()"
            ".getEntityByRecordId(dataSource, recordId);",
        ),
        # Binary expression — the value wraps on its operator.
        (
            "        long elapsedTimeNanos = (System.nanoTime() "
            "- startTime) / ONE_MILLION_CONST;",
            "        this.elapsedTimeNanos = (System.nanoTime() "
            "- startTime) / ONE_MILLION_CONST;",
        ),
        # Argument list — the value wraps inside its own parens.
        (
            "        PooledConnection pooled = new "
            "PooledConnection(this.connector.openConnection());",
            "        this.pooledConnectionAB = new "
            "PooledConnection(this.connector.openConnection());",
        ),
    ]

    @staticmethod
    def _shape(text: str, lhs: str) -> list[str]:
        """Every emitted row of the statement that starts with
        `lhs`, with the left-hand side itself replaced by a
        placeholder so two twins of equal width compare equal
        when — and only when — they wrapped the same way.

        The statement ends at the first `;` that is OUTSIDE every
        bracket opened since it began. Stopping at the first row
        ending in `;` would truncate a block-anchored value: the
        `handle(evt);` inside a block lambda ends a row, and the
        closing `});` row after it would never be compared.
        """
        lines = text.split("\n")
        start = next(
            i for i, line in enumerate(lines)
            if line.lstrip().startswith(lhs)
        )
        rows: list[str] = []
        depth = 0
        for line in lines[start:]:
            rows.append(line.replace(lhs, "<LHS>"))
            for ch in line:
                if ch in "([{":
                    depth += 1
                elif ch in ")]}":
                    depth -= 1
            if depth <= 0 and line.rstrip().endswith(";"):
                break
        return rows

    @pytest.mark.parametrize(
        "decl,assign", TWINS, ids=["chain", "binary", "arg_list"]
    )
    def test_twins_agree(self, decl: str, assign: str) -> None:
        out = self._format(decl + "\n" + assign)
        decl_lhs = decl.strip().split(" = ")[0]
        assign_lhs = assign.strip().split(" = ")[0]
        assert len(decl_lhs) == len(assign_lhs), (
            "test setup: left-hand sides must be the same width "
            f"({decl_lhs!r} vs {assign_lhs!r})"
        )
        assert (
            self._shape(out, decl_lhs)
            == self._shape(out, assign_lhs)
        ), out

    def test_twins_agree_on_the_80_column_boundary(self) -> None:
        """The last way the two could still disagree.

        `effective_max` for an expression statement subtracts the
        `;`, but only the final row ever carries it. The
        assignment used to charge every row for it and so refused
        a first row of exactly 80 that a declaration accepted.
        Only a block-anchored value exposes it — the continuation
        rows are indented from the statement, so they do not move
        with the left-hand side and the first row can sit on the
        limit by itself.
        """
        diverged = []
        on_the_limit = []
        for width in range(30, 46):
            decl_lhs = "Object " + "x" * (width - 7)
            assign_lhs = "this." + "y" * (width - 5)
            assert len(decl_lhs) == len(assign_lhs) == width
            body = (
                "        %s = someInterface.register("
                "(evt) -> { handle(evt); });\n"
                "        %s = someInterface.register("
                "(evt) -> { handle(evt); });"
                % (decl_lhs, assign_lhs)
            )
            out = self._format(body)
            decl_rows = self._shape(out, decl_lhs)
            if decl_rows != self._shape(out, assign_lhs):
                diverged.append(width)
            # `_shape` substitutes a placeholder for the left-hand
            # side, so measure the row as it was actually emitted.
            if len(decl_rows[0].replace("<LHS>", decl_lhs)) == 80:
                on_the_limit.append(width)
        # Without this the sweep passes vacuously: if the geometry
        # ever shifts so that no width lands a first row ON 80, the
        # agreement assertion below would still hold while testing
        # nothing. The divergence this pins lived at that column and
        # nowhere else.
        assert on_the_limit, (
            "no width put the first row on the 80-column limit, so "
            "this sweep no longer exercises the boundary"
        )
        assert diverged == [], diverged

    def test_declaration_keeps_the_inline_chain(self) -> None:
        """The specific regression: before the fix this emitted a
        line holding nothing but `Object cachedEntity`."""
        out = self._format(self.TWINS[0][0])
        assert (
            "Object cachedEntity = engine.getNativeApi()" in out
        ), out


class TestDeclaratorHandsBackSpeculationFlags:
    """A declarator must leave both speculation flags as it found
    them on every exit, including the new Step 1 commit.

    The resets inside the emitter are local measurement devices —
    they exist so the ladder and escape readings describe THIS
    value. But a declarator nested inside another one's value (in
    a lambda block or an anonymous-class body) runs those same
    resets, and if it returned with them cleared it would erase
    evidence the enclosing construct had already recorded. The
    outer construct would then read `False` and commit the very
    shape the flag exists to prevent.

    The emitter comments claim this at length on three exits. It
    was claimed and untested until a review asked for the nested
    case, so it is pinned here directly rather than inferred from
    an output shape.
    """

    @staticmethod
    def _emit(statement: str, **seed: bool) -> tuple[dict, str]:
        """Emit one declarator with both flags pre-set, and report
        what they hold afterwards along with the emitted text.

        `_emit_variable_declarator` emits only `NAME = value`, so
        the harness first writes the indent and the declaration's
        type the way `_emit_local_variable_declaration` would.
        Without that the value starts seven columns to the left of
        where it really would, which is enough to change which
        branch of the cascade runs — the reason the emitted text
        is returned and asserted on rather than trusted.
        """
        source = (
            "public class A\n{\n    void m()\n    {\n"
            + statement
            + "\n    }\n}\n"
        ).encode()
        tree = format_java.parse_source(source)
        stack = [tree.root_node]
        node = None
        while stack:
            current = stack.pop()
            if current.type == "variable_declarator":
                node = current
                break
            stack.extend(reversed(current.children))
        assert node is not None, "no variable_declarator parsed"
        emitter = format_java.Emitter()
        emitter.push_indent()
        emitter.push_indent()
        emitter.write_indent()
        emitter.write("Object ")
        for name, value in seed.items():
            # `setattr` would happily invent the attribute, so a
            # flag renamed in `Emitter` would leave this test
            # asserting on something the emitter never reads.
            assert hasattr(emitter, name), name
            setattr(emitter, name, value)
        format_java._emit_variable_declarator(emitter, source, node)
        text = "\n".join([*emitter._lines, emitter._current])
        return {name: getattr(emitter, name) for name in seed}, text

    INLINE = _INLINE_DECLARATION
    LADDERS = _LADDERING_DECLARATION

    @pytest.mark.parametrize(
        "statement,commits_inline",
        [(INLINE, True), (LADDERS, False)],
        ids=["step1_commit", "break_at_equals"],
    )
    def test_incoming_flags_survive(
        self, statement: str, commits_inline: bool
    ) -> None:
        """An enclosing construct's evidence is not cleared, on
        the Step 1 commit AND on the exit that rejects it."""
        flags, text = self._emit(
            statement,
            _anchor_escaped=True,
            _chain_ladder_fired=True,
        )
        # Assert the two cases really do take different exits, so
        # a geometry change cannot quietly collapse them into one.
        # The test must read the FIRST row: break-at-`=` puts the
        # same `= engine.getNativeApi()` text on its continuation,
        # so searching the whole emission matches either shape.
        kept_inline = " = engine.getNativeApi()" in text.split(
            "\n"
        )[0]
        assert kept_inline is commits_inline, text
        assert flags == {
            "_anchor_escaped": True,
            "_chain_ladder_fired": True,
        }, text

    def test_step1_commit_does_not_invent_a_ladder(self) -> None:
        """The converse: a clean value must not report one.

        `_chain_ladder_fired` is per-construct, so a declarator
        that committed the dot-aligned shape has to come back
        False rather than leaking its own speculation.
        """
        flags, text = self._emit(
            self.INLINE,
            _anchor_escaped=False,
            _chain_ladder_fired=False,
        )
        assert flags == {
            "_anchor_escaped": False,
            "_chain_ladder_fired": False,
        }, text


class TestInlineValueGuardedAgainstLadder:
    """Admitting a multi-row value is correct only while the value
    kept its clean shape.

    Accepting any emission whose rows happen to fit also accepts
    the dangling-receiver ladder, because the chain engine falls
    back to it internally and every row it produces is short:

        Object entityForThisRecord = engine
            .getNativeApi()
            .getEntityByRecordId(dataSource, recordId);

    That shape is the one the release's chain-head work removed,
    and width alone cannot see it — so the guard reads the ladder
    and orphan flags rather than the ruler. Dropping the guard
    roughly triples dangling receivers across the trial corpus
    while appearing to IMPROVE compliance, since ladder rows are
    short. The CHANGELOG carries the measured counts; they are not
    repeated here, because a number in two places drifts in one of
    them — which is exactly what happened to these.
    """

    @staticmethod
    def _format(body: str) -> str:
        return _format_in_method(
            body,
            "void m(SzEngine engine, String dataSource,\n"
            "           String recordId)",
        )

    @staticmethod
    def _dangling_heads(text: str) -> list[str]:
        lines = text.split("\n")
        return [
            lines[i] for i in range(len(lines) - 1)
            if lines[i + 1].lstrip().startswith(".")
            and re.search(r"[=(,]\s*[A-Za-z_][A-Za-z0-9_.]*\s*$",
                          lines[i])
        ]

    LADDERS = _LADDERING_DECLARATION

    # Both ladder tests also pass on the pre-change formatter,
    # whose Step 1 refused every multi-row value and so could not
    # reach the ladder either. They discriminate against the
    # NAIVE widening of Step 1 — the one-line "every row fits"
    # test — which is the change a future reader is most likely
    # to try.
    def test_ladder_is_not_accepted_inline(self) -> None:
        out = self._format(self.LADDERS)
        assert self._dangling_heads(out) == [], out

    def test_ladder_falls_back_to_break_at_equals(self) -> None:
        out = self._format(self.LADDERS)
        assert "Object entityForThisRecord\n" in out, out
        assert (
            "            = engine.getNativeApi()"
            ".getEntityByRecordId(dataSource, recordId);" in out
        ), out

    def test_neighbors_decide_independently(self) -> None:
        """A statement that falls back must not drag its
        neighbor with it, in either order."""
        fits = (
            "        Object entity = engine.getNativeApi()"
            ".getEntityByRecordId(dataSource, recordId);"
        )
        first = self._format(fits + "\n" + self.LADDERS)
        second = self._format(self.LADDERS + "\n" + fits)
        for out in (first, second):
            assert (
                "Object entity = engine.getNativeApi()" in out
            ), out
            assert "Object entityForThisRecord\n" in out, out
        # Order must not change either statement's answer.
        assert sorted(first.split("\n")) == sorted(
            second.split("\n")
        ), (first, second)


class TestBreakProbeIsShared:
    """The break-at-`=` probe must have exactly one definition.

    0.7.0's headline fix exists because `_emit_variable_declarator`
    and `_emit_assignment_expression` had drifted apart while a
    comment asserted they had not. The probe was the last place
    that arrangement survived: two copies of a condition and a note
    saying "hold these identical". Extracting `_break_probe_wins`
    replaced the note; these tests stop a future edit from quietly
    reintroducing a second copy.
    """

    # These two read source text, which is ordinarily the wrong
    # tool. It is the right one here, and the history says why: the
    # two probes were OUTPUT-IDENTICAL on every input anyone could
    # find, so no behavioral test could have caught them drifting
    # — the twin-agreement tests in this file were green through
    # the whole period the conditions disagreed. What needs pinning
    # is the structure, not the output.
    #
    # The helper is referenced through `__name__` rather than a
    # literal, so renaming it keeps these honest instead of
    # silently passing.
    def test_both_emitters_call_the_shared_helper(self) -> None:
        """Parsed, not grepped.

        A substring search is satisfied by a comment or docstring
        that merely mentions the helper, so it could pass with the
        real call deleted. An `ast.Call` node cannot be written in
        a comment.
        """
        import ast
        import inspect
        import textwrap

        name = format_java._break_probe_wins.__name__
        for fn in (
            format_java._emit_variable_declarator,
            format_java._emit_assignment_expression,
        ):
            tree = ast.parse(
                textwrap.dedent(inspect.getsource(fn))
            )
            calls = [
                node for node in ast.walk(tree)
                if isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == name
            ]
            assert calls, (
                "%s contains no call to %s" % (fn.__name__, name)
            )

    def test_the_helper_has_one_definition(self) -> None:
        """A second copy is how the two drifted the first time.

        Parsed for the same reason as the test above: counting the
        text `def <name>(` would also match a comment or docstring
        that happened to contain it.
        """
        import ast

        name = format_java._break_probe_wins.__name__
        tree = ast.parse(
            Path(format_java.__file__).read_text(encoding="utf-8")
        )
        definitions = [
            node for node in ast.walk(tree)
            if isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef)
            )
            and node.name == name
        ]
        assert len(definitions) == 1, definitions

    @staticmethod
    def _probe(rows: list[str], column: int, reserve: int,
               laddered: bool = False, escaped: bool = False,
               extra_tail: int = 0) -> bool:
        emitter = format_java.Emitter()
        emitter._lines = list(rows)
        emitter._current = "x" * column
        emitter.set_tail_reserve(reserve)
        emitter._chain_ladder_fired = laddered
        emitter._anchor_escaped = escaped
        return format_java._break_probe_wins(
            emitter, 0, extra_tail=extra_tail
        )

    def test_ladder_loses(self) -> None:
        assert self._probe([], 10, 0, laddered=True) is False

    def test_clean_short_emission_wins(self) -> None:
        assert self._probe(["a" * 40], 10, 0) is True

    def test_row_above_the_limit_loses(self) -> None:
        assert self._probe(["a" * 81], 10, 0) is False
        assert self._probe(["a" * 80], 10, 0) is True

    def test_final_row_is_charged_the_tail(self) -> None:
        """Only the last row pays `extra_tail` + the reserve."""
        # 80 columns with nothing to follow: fits.
        assert self._probe([], 80, 0) is True
        # The same row with a `;` still to write: does not.
        assert self._probe([], 80, 0, extra_tail=1) is False
        # And the reserve stacks on top of `extra_tail`.
        assert self._probe([], 79, 1, extra_tail=1) is False
        assert self._probe([], 78, 1, extra_tail=1) is True

    def test_anchor_escape_does_not_lose_the_probe(self) -> None:
        """An escape is a reason to back off TO this shape.

        The probe IS the break-at-`=` shape, so there is nothing
        further to back off to. Pinned because a previous commit
        added this check on the assignment side alone, justified by
        the claim that the declarator already made it — it did not.
        """
        assert self._probe(["a" * 40], 10, 0, escaped=True) is True


class TestAnnotationArgumentWrap:
    """Spec A3: annotation arguments wrap like call arguments.

    "Treat `@Annotation(...)` as a call site for wrapping
    purposes." Until this landed, `_emit_annotation_argument_list`
    emitted one line and nothing else — the cascade the spec
    describes had never been written. An annotation that did not
    fit ran past 80 columns, and silently, because advisories fire
    from a cascade's terminal commit and there was no cascade.
    Five such lines sit in the trial corpus, all of them real
    checkstyle LineLength failures.
    """

    @staticmethod
    def _fmt(annotation: str) -> list[str]:
        src = (
            "public class A\n{\n    %s\n    public void m()\n"
            "    {\n    }\n}\n" % annotation
        ).encode()
        out = format_java.format_source(src, warnings_out=[])
        out = out.decode()
        # Collect the annotation rows: everything between the
        # class's opening brace and the method that follows.
        # Keyed off the brace rather than a fixed `[2:]` slice,
        # which silently assumed a two-line class header.
        rows = []
        started = False
        for line in out.split("\n"):
            if not started:
                started = line.strip() == "{"
                continue
            if line.strip().startswith("public void"):
                break
            if line.strip():
                rows.append(line)
        return rows

    def test_fitting_annotation_is_left_alone(self) -> None:
        rows = self._fmt("@ValueSource(ints = { 1, 2, 3 })")
        assert rows == ["    @ValueSource(ints = { 1, 2, 3 })"], rows

    def test_overflowing_annotation_breaks_after_paren(
        self,
    ) -> None:
        rows = self._fmt(
            "@ValueSource(ints = { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, "
            "10, 11, 12, 13, 14, 15 })"
        )
        assert rows[0].rstrip() == "    @ValueSource(", rows
        assert all(len(r) <= 80 for r in rows), rows

    def test_named_pairs_take_a_row_each(self) -> None:
        rows = self._fmt(
            '@DisabledIf(value = "checkBootstrapBuild", '
            'disabledReason = "This test only runs against a '
            'bootstrap build")'
        )
        assert rows[0].rstrip() == "    @DisabledIf(", rows
        assert len(rows) == 3, rows
        assert all(len(r) <= 80 for r in rows), rows

    def test_sole_array_keeps_the_list_inline(self) -> None:
        """The one case that does NOT delegate.

        Breaking after `(` is worth a line only if what follows
        then fits on one row. When the array must span rows
        anyway, breaking strands its `{` on a row of its own and
        pushes every element four columns right — which on a long
        element makes an over-80 line worse. Measured on the real
        corpus shape: 112 columns becomes 116.
        """
        long_row = '"' + "s" * 100 + '"'
        rows = self._fmt(
            "@CsvSource({ %s, %s })" % (long_row, long_row)
        )
        # The `{` stays with the `(`, not stranded on its own row.
        assert rows[0].rstrip().endswith("({"), rows
        assert not any(r.strip() == "{" for r in rows), rows

    def test_sole_array_still_breaks_when_that_helps(self) -> None:
        """The converse: when the array DOES fit on the
        continuation row, the break is taken and saves a line."""
        rows = self._fmt(
            "@ValueSource(longs = { 0L, 1L, 2L, 20L, 40L, 80L, "
            "160L, 3200L, 64000L, 128345789L })"
        )
        assert rows[0].rstrip() == "    @ValueSource(", rows
        assert len(rows) == 2, rows
        assert all(len(r) <= 80 for r in rows), rows

    def test_marker_annotations_are_untouched(self) -> None:
        """`@Override` has no argument list at all and must not
        be reached by any of this."""
        rows = self._fmt("@Override")
        assert rows == ["    @Override"], rows


class TestPreservedArgListWarnsOnOverflow:
    """An argument list that carries a comment is replayed from
    source verbatim, and that replay can land over 80 columns.

    The verbatim path returns before every other advisory site in
    the cascade, so without its own call nothing warns — the build
    fails checkstyle and the formatter that produced the line says
    nothing. 0.6.0 did not have this gap because it did not take
    the verbatim path here; it emitted `f(/* c */, a)`, with a
    spurious comma, which does not parse. Preserving the rows is
    the fix, and this is the advisory that keeps the fix from
    being silent.
    """

    @staticmethod
    def _warn(body: str) -> list:
        collector: list = []
        source = (
            "public class A\n{\n    void m()\n    {\n"
            + body
            + "\n    }\n}\n"
        ).encode()
        format_java.format_source(source, warnings_out=collector)
        return collector

    def test_an_over_long_preserved_row_fires(self) -> None:
        warnings = self._warn(
            "        doSomething(/* a very long leading "
            "explanation here */ alphaBetaGamma, "
            "deltaEpsilonZeta, etaThetaIotaKappa);"
        )
        assert len(warnings) == 1, warnings
        assert warnings[0].width > 80, warnings[0]
        assert "preserved verbatim" in warnings[0].message

    def test_a_preserved_row_that_fits_stays_quiet(self) -> None:
        """The advisory early-returns when nothing is over the
        limit, so preserving a short commented list is silent."""
        assert self._warn("        f(/* c */ a, b);") == []

    def test_a_csoff_region_is_not_advised_about(self) -> None:
        """A CSOFF region is the developer having already told
        checkstyle to ignore these lines, so no build failure is
        coming and an advisory would be pure noise.

        This path is taken for two different reasons — interleaved
        comments and a CSOFF region — and only the first wants a
        warning. Found by running the consumer trial: all 14
        advisories this fired on corpus-wide were inside CSOFF
        regions, i.e. it was firing exclusively where checkstyle
        would not complain.

        The per-line exemption filter cannot catch this. It models
        the `ignorePattern`; CSOFF is a separate
        `SuppressWithPlainTextCommentFilter` mechanism that needs
        the file, not the line.
        """
        warnings = self._warn(
            "        // CSOFF\n"
            "        doSomething(/* a very long leading "
            "explanation here */ alphaBetaGamma, "
            "deltaEpsilonZeta, etaThetaIotaKappa);\n"
            "        // CSON"
        )
        assert warnings == [], warnings


class TestCStyleArrayDimensionsSurvive:
    """Java allows the brackets on either side of the name:
    `int[] a` puts them in the type, `int a[]` puts them in a
    `dimensions` child of the declaration. Both declare `int[]`.

    The second form was emitted without the brackets, so
    `main(String args[])` became `main(String args)` — a
    different method, and in general code that no longer
    compiles. Verified with the JDK 21 compiler: before the fix the
    formatted file failed with "for-each not applicable to
    expression type" and "int[] cannot be converted to int".

    No file in the trial corpus uses this form, which is why the
    AST round-trip gate never caught it: the gate can only compare
    shapes the corpus contains. The measured counts are in the
    CHANGELOG, not quoted here, because they drift.
    """

    @staticmethod
    def _fmt(body: str) -> str:
        source = ("public class A\n{\n" + body + "\n}\n").encode()
        return format_java.format_source(
            source, warnings_out=[]
        ).decode()

    def test_parameter_keeps_its_brackets(self) -> None:
        out = self._fmt("    void m(int a[], String b)\n    {\n    }")
        assert "int a[]" in out, out

    def test_main_signature_is_not_rewritten(self) -> None:
        """The idiom most likely to meet this defect."""
        out = self._fmt(
            "    public static void main(String args[])\n"
            "    {\n    }"
        )
        assert "String args[]" in out, out

    def test_brackets_survive_a_wrapped_parameter_list(self) -> None:
        """The aligned P2/P3 path pads names into a column and
        emitted the name alone; the dimensions trail the name, so
        they must follow the padding."""
        out = self._fmt(
            "    void methodWithAVeryLongNameIndeed(int alphaBeta[],"
            " String gammaDelta, String epsilonZeta)\n    {\n    }"
        )
        assert "int" in out and "alphaBeta[]" in out, out
        assert len(out.split("\n")) > 5, out

    def test_c_style_return_dimension_survives(self) -> None:
        """`int m()[]` puts the dimensions between the parameter
        list and `throws`."""
        out = self._fmt("    int m()[]\n    {\n        return null;\n    }")
        assert "m()[]" in out, out

    def test_bracketed_type_form_is_unaffected(self) -> None:
        out = self._fmt("    void m(int[] a)\n    {\n    }")
        assert "int[] a" in out, out


class TestMultiRowReceiverParameterDoesNotCrash:
    """`Emitter.write` rejects newlines, and a receiver parameter
    was written with its source text unchanged. An author who
    broke the line between the type and `this` produced a
    `ValueError`, which `format_file.py` reports as PARSE ERROR
    and exits 1 on — a crash on valid Java.

    0.6.0 did not crash here; it DELETED the receiver parameter
    from the signature instead. Neither is acceptable, so the
    rows are joined.
    """

    @staticmethod
    def _fmt(body: str) -> str:
        source = ("public class A\n{\n" + body + "\n}\n").encode()
        return format_java.format_source(
            source, warnings_out=[]
        ).decode()

    @staticmethod
    def _parses(text: str) -> bool:
        tree = format_java.parse_source(text.encode())
        stack = [tree.root_node]
        while stack:
            node = stack.pop()
            if node.type == "ERROR" or node.is_missing:
                return False
            stack.extend(node.children)
        return True

    def test_multi_row_receiver_is_joined_not_raised(self) -> None:
        out = self._fmt(
            "    void methodWithAVeryLongName(A\n"
            "            this, int alphaBetaGammaDelta,"
            " int epsilonZetaEtaTheta, int iotaKappaLambdaMu)\n"
            "    {\n    }"
        )
        # The receiver lands on ONE row: find the row carrying it
        # and check `this` is on it. The first draft of this test
        # asserted `"\n" not in "A this"` — a string literal, which
        # can never fail and checked nothing.
        rows = [r for r in out.split("\n") if "A this" in r]
        assert len(rows) == 1, out
        assert rows[0].rstrip().endswith("A this,"), out
        assert self._parses(out), out

    def test_line_comment_keeps_its_own_row(self) -> None:
        """A `//` comment is terminated by its newline and nothing
        else. Joining the rows would pull `this` and the comma
        after it inside the comment — `A // why this,` — which
        does not parse. The rows are kept instead.
        """
        out = self._fmt(
            "    void methodWithAVeryLongName(A // why\n"
            "            this, int alphaBetaGammaDelta,"
            " int epsilonZetaEtaTheta, int iotaKappaLambdaMu)\n"
            "    {\n    }"
        )
        assert "// why" in out, out
        assert "// why this" not in out, out
        assert self._parses(out), out

    def test_block_comment_still_joins(self) -> None:
        """A `/* */` comment has an explicit terminator, so the
        rows can be joined without swallowing anything."""
        out = self._fmt(
            "    void methodWithAVeryLongName(A /* why */\n"
            "            this, int alphaBetaGammaDelta,"
            " int epsilonZetaEtaTheta, int iotaKappaLambdaMu)\n"
            "    {\n    }"
        )
        assert "A /* why */ this," in out, out
        assert self._parses(out), out

    def test_single_row_receiver_is_unchanged(self) -> None:
        out = self._fmt("    void m(A this)\n    {\n    }")
        assert "void m(A this)" in out, out


class TestUncommonShapesNeverCorrupt:
    """A grammar-shape sweep over constructs the trial corpus does
    not contain.

    Rounds 24 and 25 of this release both found defects in shapes
    absent from the corpus — C-style array dimensions on a
    parameter, and a receiver parameter broken across rows. The
    AST round-trip gate could not have caught either, because it
    compares the formatter against itself on corpus files, and
    these shapes are not in any of them.

    The invariant is deliberately weak, so it stays true as
    support grows: for every shape, the formatter either

      - formats it, and the output parses and is idempotent, or
      - declines it with `NotImplementedError`, which the CLI
        reports as REFUSED, exits 0 on and leaves the file
        byte-identical.

    What it must never do is raise some other exception, emit
    output that does not parse, or fail to converge. A shape that
    gains support simply moves from the second branch to the
    first without editing this test.
    """

    SHAPES = {
        "static_init": "class A { static { f(); } }",
        "instance_init": "class A { { f(); } }",
        "labeled_break":
            "class A { void m() { outer: for (int i = 0; i < 2; i++)"
            " { break outer; } } }",
        "synchronized": "class A { void m() { synchronized (this) { f(); } } }",
        "do_while": "class A { void m() { do { f(); } while (x > 0); } }",
        "nested_ternary": "class A { int m() { return a ? b : c ? d : e; } }",
        "array_of_arrays":
            "class A { int[][] m() { return new int[2][3]; } }",
        "generic_varargs":
            "class A { @SafeVarargs final <T> void m(T... t) { } }",
        "wildcard_super":
            "class A { void m(java.util.List<? super Number> l) { } }",
        "intersection_cast":
            "class A { void m() { Object o ="
            " (Runnable & java.io.Serializable) null; } }",
        "anonymous_class":
            "class A { Runnable r = new Runnable()"
            " { public void run() { } }; }",
        "enum_with_body":
            "enum E { A { int f() { return 1; } }, B;"
            " int f() { return 0; } }",
        "interface_default":
            "interface I { default int f() { return 1; }"
            " static int g() { return 2; } }",
        "record_compact_ctor":
            "record R(int a) { R { if (a < 0) throw"
            " new IllegalArgumentException(); } }",
        "sealed_permits":
            "sealed class A permits B { } final class B extends A { }",
        "switch_arrow_yield":
            "class A { int m(int x) { return switch (x)"
            " { case 1 -> 1; default -> { yield 2; } }; } }",
        "instanceof_pattern":
            "class A { void m(Object o)"
            " { if (o instanceof String s) { f(s); } } }",
        "try_with_resources":
            "class A { void m() throws Exception"
            " { try (AutoCloseable c = null) { f(); } } }",
        "multi_catch":
            "class A { void m() { try { f(); }"
            " catch (RuntimeException | Error e) { } } }",
        "annotation_decl":
            '@interface Ann { String value() default "x"; }',
        "explicit_type_args":
            "class A { void m()"
            " { java.util.Collections.<String>emptyList(); } }",
        "nested_generics":
            "class A { java.util.Map<String,"
            " java.util.List<Integer>> m() { return null; } }",
        "assert_statement":
            'class A { void m() { assert 1 > 0 : "msg"; } }',
        "typed_lambda_params":
            "class A { void m() { java.util.function.BiFunction<"
            "Integer, Integer, Integer> f ="
            " (Integer a, Integer b) -> a + b; } }",
        "method_reference":
            "class A { void m() { Runnable r = System.out::println; } }",
        "nested_array_init": "class A { int[][] a = { { 1, 2 }, { 3 } }; }",
        "numeric_literals":
            "class A { int a = 0xFF_FF; int b = 0b1010; long c = 1_000L; }",
        "c_style_field_dims": "class A { int a[] = null, b[][] = null; }",
        "c_style_ctor_param": "class A { A(int x[]) { } }",
    }

    @staticmethod
    def _signature(text: str) -> tuple[str, ...]:
        """Pre-order sequence of named node types, skipping the
        nodes the formatter is allowed to reshape. Mirrors
        `test_fuzz_corpus._named_node_signature`; kept local so
        this class does not import across test modules.
        """
        skip = (
            "block_comment", "line_comment",
            "enum_body_declarations", "block",
        )
        out: list[str] = []
        stack = [format_java.parse_source(text.encode()).root_node]
        while stack:
            node = stack.pop()
            if node.is_named and node.type not in skip:
                out.append(node.type)
            stack.extend(reversed(node.children))
        return tuple(out)

    @staticmethod
    def _has_error(text: str) -> bool:
        tree = format_java.parse_source(text.encode())
        stack = [tree.root_node]
        while stack:
            node = stack.pop()
            if node.type == "ERROR" or node.is_missing:
                return True
            stack.extend(node.children)
        return False

    def test_most_shapes_actually_format(self) -> None:
        """Guard the sweep against passing vacuously.

        `test_formats_cleanly_or_refuses` accepts a refusal, so if
        a regression made the formatter decline everything, every
        case would still pass while checking nothing. This pins
        that the large majority genuinely format, so mass refusal
        shows up as a failure here rather than as silence there.

        The bound is loose on purpose: a shape moving from the
        refusal branch to the formatting branch is progress and
        must not fail the suite.
        """
        formatted = refused = 0
        for source in self.SHAPES.values():
            if self._has_error(source):
                continue
            try:
                format_java.format_source(
                    source.encode(), warnings_out=[]
                )
            except NotImplementedError:
                refused += 1
            else:
                formatted += 1
        assert formatted + refused == len(self.SHAPES), (
            formatted, refused
        )
        assert formatted >= 20, (formatted, refused)

    @pytest.mark.parametrize(
        "source", list(SHAPES.values()), ids=list(SHAPES)
    )
    def test_formats_cleanly_or_refuses(self, source: str) -> None:
        if self._has_error(source):
            pytest.skip("grammar does not parse this input")
        try:
            out = format_java.format_source(
                source.encode(), warnings_out=[]
            ).decode()
        except NotImplementedError:
            return  # The documented refusal path.
        assert not self._has_error(out), out
        twice = format_java.format_source(
            out.encode(), warnings_out=[]
        ).decode()
        assert twice == out, (out, twice)
        # Parse-and-converge alone is too weak to catch the kind of
        # defect this class exists for: dropping `[]` from
        # `int x[]` yields `int x`, which parses and converges
        # perfectly well while declaring a different type. The
        # named-node signature is what notices the missing
        # `dimensions` node.
        assert (
            self._signature(out) == self._signature(source)
        ), (source, out)


class TestEnumConstantReservesItsSeparator:
    """An enum constant's trailing `,` or `;` is written by the
    PARENT after the constant returns, so the constant's own wrap
    engine only avoids overflow if it is told the separator is
    coming.

    It was not. Every enum constant was measured one column short.
    Usually harmless; once it packed an argument list to exactly 80
    and the separator took the row to 81 -- silently, because from
    the engine's side nothing failed and no cascade reached a
    warning exit. 0.6.0 emitted the same input correctly, so this
    was a 0.7.0 regression, found adopting 0.7.0 in `sz-sdk-java`.

    The declarator reserves one column for its `;` the same way.
    This site was simply missed.
    """

    @staticmethod
    def _fmt(body: str) -> str:
        return format_java.format_source(
            body.encode(), warnings_out=[]
        ).decode()

    @classmethod
    def _over_limit(cls, body: str) -> list[str]:
        """Format `body` and return the rows past 80 columns."""
        return [
            row for row in cls._fmt(body).split("\n") if len(row) > 80
        ]

    def test_packed_arguments_do_not_overflow(self) -> None:
        over = self._over_limit(
            "public enum SzFlag\n{\n"
            "    SZ_ENTITY_INCLUDE_RECORD_FEATURE_DETAILS(\n"
            "        SzFlags.SZ_ENTITY_INCLUDE_RECORD_FEATURE_DETAILS,\n"
            "        SZ_RECORD_PREVIEW_SET),\n\n"
            "    SZ_OTHER(1L, SZ_RECORD_PREVIEW_SET);\n}\n"
        )
        assert over == [], over

    def test_last_constant_reserves_its_semicolon(self) -> None:
        """The `;` branch, not just the `,` branch.

        `_emit_enum_body_members` writes `;` after the LAST
        constant and `,` after every other, from two arms of the
        same `if`. The reserve has to cover both. The overflow
        case above only exercises the comma arm, so this moves the
        same packed constant to the end of the enum: unfixed it
        emits 81 columns there too.
        """
        body = (
            "public enum E\n{\n"
            "    SHORT_ONE(1L),\n\n"
            "    SZ_ENTITY_INCLUDE_RECORD_FEATURE_DETAILS(\n"
            "        SzFlags.SZ_ENTITY_INCLUDE_RECORD_FEATURE_DETAILS,\n"
            "        SZ_RECORD_PREVIEW_SET);\n}\n"
        )
        assert self._over_limit(body) == [], self._fmt(body)
        # The constant really is last, so it really is the `;` arm
        # that ran. An earlier version of this line was
        # `endswith(...) or ";" in out`, whose second branch is
        # true for any input containing a semicolon -- which this
        # one does. It asserted nothing.
        assert self._fmt(body).rstrip().endswith(";\n}"), self._fmt(body)

    def test_constant_with_a_class_body_is_unaffected(self) -> None:
        """A constant carrying a body ends at its closing brace,
        and the separator follows that. The reserve wraps the whole
        constant, so this shape stays correct rather than gaining
        a stray column."""
        over = self._over_limit(
            "public enum E\n{\n"
            "    PLUS(\"plus\", 1)\n    {\n"
            "        int f() { return 1; }\n    },\n\n"
            "    MINUS(2L);\n}\n"
        )
        assert over == [], over

    def test_no_enum_constant_row_exceeds_the_limit(self) -> None:
        """The invariant, not one shape: sweep constant-name widths
        across the boundary so a row that lands at exactly 80
        before its separator is caught wherever it occurs.

        A single example would pass against a formatter that merely
        happened to break differently; only the sweep pins that no
        width packs to 80-plus-separator.
        """
        for pad in range(0, 24):
            name = "A" * (10 + pad)
            over = self._over_limit(
                "public enum E\n{\n"
                f"    {name}(SomeClass.A_CONSTANT_VALUE, ANOTHER_VALUE),\n\n"
                "    TRAILING(1L);\n}\n"
            )
            # Only a token that cannot be split may exceed the
            # limit, and these inputs all have a break point.
            assert over == [], (pad, over)

    def test_advisory_width_matches_the_emitted_row(self) -> None:
        """The same missing reserve under-reported advisory widths
        by one, which is how the cause was confirmed: an
        identifier that cannot be split produced a 92-column row
        and the advisory called it 91."""
        warnings: list = []
        src = (
            "public enum E\n{\n"
            "    A_CONSTANT(SomeClass."
            "AN_EXTREMELY_LONG_STATIC_CONSTANT_NAME_THAT_CANNOT"
            "_POSSIBLY_FIT_ANYWHERE);\n}\n"
        )
        out = format_java.format_source(
            src.encode(), warnings_out=warnings
        ).decode()
        widest = max(len(row) for row in out.split("\n"))
        assert widest > 80, out
        assert warnings, "a row that cannot fit must warn"
        assert warnings[0].width == widest, (warnings[0].width, widest)


class TestSnippetLayout:
    """Javadoc snippet markup in demo code: regions are measured from
    their own indent, and a row that carries a markup tag is never
    wrapped. The fixtures under `snippet_markup/` cover the emitted
    shapes; these pin the markup parsing they depend on.
    """

    @staticmethod
    def _layout(body: str) -> format_java._SnippetLayout:
        src = "public class T\n{\n    void t()\n    {\n" + body + "    }\n}\n"
        return format_java._SnippetLayout(format_java.parse_source(
            src.encode()
        ))

    def test_tags_and_quoted_attributes(self) -> None:
        """Several tags per comment; a quoted value is one token, so a
        `region` inside a regex is not a region attribute."""
        tags = format_java._snippet_tags(
            '// @replace regex="region = " replacement=""'
            ' @highlight region type=italic'
        )
        assert tags == [
            ("replace", {"regex": "region = ", "replacement": ""}),
            ("highlight", {"region": None, "type": "italic"}),
        ]

    def test_ordinary_comment_is_not_markup(self) -> None:
        assert format_java._snippet_tags("// see @highlight docs") == []
        assert format_java._snippet_tags("// @param is not markup") == []

    def test_named_end_closes_its_own_region(self) -> None:
        """`@end region="outer"` closes the `@start`, not the
        highlight region opened inside it, which a bare `@end`
        closes: `b()` is inside the region and `c()` is not."""
        body = (
            '        // @start region="outer"\n'
            '        // @highlight region="hl"\n'
            "        a();\n"
            "        // @end\n"
            "        b();\n"
            '        // @end region="outer"\n'
            "        c();\n"
        )
        layout = self._layout(body)
        assert len(layout.regions) == 1
        first, last, _ = layout.regions[0]
        src = body.encode()
        offset = len(b"public class T\n{\n    void t()\n    {\n")
        assert first < offset + src.index(b"b();") < last
        assert last < offset + src.index(b"c();")

    def test_only_the_outermost_start_region_is_kept(self) -> None:
        layout = self._layout(
            '        // @start region="outer"\n'
            '        // @start region="inner"\n'
            "        a();\n"
            '        // @end region="inner"\n'
            '        // @end region="outer"\n'
        )
        assert len(layout.regions) == 1

    def test_unbalanced_end_is_ignored(self) -> None:
        layout = self._layout(
            '        // @end region="nothing"\n        a();\n'
        )
        assert layout.regions == []

    def test_file_without_markup_keeps_the_plain_emitter(self) -> None:
        """No markup means no layout: every non-demo file formats
        exactly as before."""
        layout = self._layout("        a();  // an ordinary comment:\n")
        assert not layout.regions and not layout.unlimited


class TestTrailingLineComments:
    """A trailing `//` comment is kept beside its row, not in it, so it
    never changes the code's layout and may run past the limit. The
    shared checkstyle LineLength `ignorePattern` accepts such a row
    when its code fits.
    """

    @staticmethod
    def _format(body: str) -> tuple[str, list[format_java.FormatterWarning]]:
        src = "class T\n{\n    void m()\n    {\n" + body + "    }\n}\n"
        warnings: list[format_java.FormatterWarning] = []
        out = format_java.format_source(src.encode(), warnings_out=warnings)
        return out.decode(), warnings

    def test_overflowing_comment_stays_on_its_row(self) -> None:
        """The `=` decision measured the comment and broke the chain
        differently than it would without it; it no longer does."""
        chain = (
            "        JsonObject config = Json\n"
            "            .createObjectBuilder()\n"
            "            .add(AbstractSchedulingService.CONCURRENCY_KEY, 1){}\n"
            "            .add(AbstractSchedulingService.POSTPONED_TIMEOUT_KEY, 100)\n"
            "            .build();\n"
        )
        comment = "  // Single thread to force serialization"
        with_comment, warnings = self._format(chain.format(comment))
        without, _ = self._format(chain.format(""))
        assert with_comment.replace(comment, "") == without
        assert comment + "\n" in with_comment
        assert warnings == []

    def test_simple_statement_keeps_its_comment_and_layout(self) -> None:
        out, warnings = self._format(
            "        Scheduler scheduler = service.createScheduler(false);"
            "  // false = primary tasks\n"
        )
        assert (
            "        Scheduler scheduler = service.createScheduler(false);"
            "  // false = primary tasks\n"
        ) in out
        assert warnings == []

    def test_code_after_a_trailing_comment_is_refused(self) -> None:
        emitter = format_java.Emitter()
        emitter.write("x();  ")
        emitter.write_trailing_line_comment("// note")
        assert emitter.column == len("x();")
        emitter.write("  ")
        with pytest.raises(ValueError):
            emitter.write("y();")

    def test_restore_drops_a_speculative_comment(self) -> None:
        emitter = format_java.Emitter()
        emitter.write("a();")
        emitter.newline()
        saved = emitter.snapshot()
        emitter.write("b();  ")
        emitter.write_trailing_line_comment("// gone")
        emitter.newline()
        emitter.restore(saved)
        emitter.write("c();  ")
        emitter.write_trailing_line_comment("// kept")
        assert emitter.finish() == b"a();\nc();  // kept\n"

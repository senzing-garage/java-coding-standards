# Changelog

All notable changes to this project will be documented in this file.

The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
[markdownlint](https://dlaa.me/markdownlint/),
and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- The `spotbugs` profile binds `check` to `verify` instead of `validate`,
  so it analyses compiled classes rather than none, and gates at
  `failThreshold High` from plugin scope. **Expect previously invisible
  findings on adoption.** Fix them; suppress only what
  `docs/faqs/conventions/spotbugs-suppression-policy.md` allows.

### Added

- `adoption/claude-md-templates/spotbugs-exclude-template.xml` — the shape
  of a `spotbugs-exclude.xml`, for projects that need one. Nothing is
  mandatory; a project with no exclusions carries no file and no
  `<excludeFilterFile>` line.
- `docs/faqs/conventions/spotbugs-suppression-policy.md`.

## [0.8.0] - 2026-12-07

Defects and spec gaps found while adopting 0.7.1 in
`data-mart-replicator`. This is a minor release because it changes
normative rules in the standards, not just the formatter's
conformance to them: balanced argument splits, when to break at `=`,
how a method chain falls back, a new parameter priority, and the rule
that no break lands level with the row it continues.

Expect a large diff when adopting. Formatting the five adopting
repositories with 0.8.0 instead of 0.7.1 changes 296 of their 536
files; see "Verification". Format the whole source tree once, in its
own commit, before making other changes.

### Changed

**Method-call priority 2 splits for balance, not as late as
possible.** Of the two-line, paren-aligned splits that fit, the one
whose two lines carry the closest amount of text _after the `(`_
wins, ties going to the call line. The indent and the call's prefix
are not counted, so it is the call that is balanced, not the line.

```java
// 0.7.1 — latest comma that fits
SzRecord record = new SzRecord("CUSTOMERS", "REC-001", "NAME+DOB",
                               null);

// 0.8.0 — best balanced comma
SzRecord record = new SzRecord("CUSTOMERS", "REC-001",
                               "NAME+DOB", null);
```

If even the best split leaves the continuation line under 60% of
the call line, priority 2 is lopsided and the list goes to priority
3, one argument per line (skipping priority 2b). A continuation
line that is _longer_ than the call line is never lopsided — a long
last argument such as an assertion message stays priority 2 — and
two-argument calls are exempt.

```java
// 0.7.1
this.saveDemoResult("findInterestingEntitiesByEntityIdDefault", demoResult,
                    true);

// 0.8.0
this.saveDemoResult("findInterestingEntitiesByEntityIdDefault",
                    demoResult,
                    true);
```

Across the four-repo, 504-file corpus this re-splits about 355
calls, moves 55 to priority 3 and shortens 23 (below); lines over
80 and advisories are unchanged and a second pass changes nothing.
Fixtures `arg_list_wrap/25` and `/26` cover the two rules;
`explicit_constructor_invocation/01` and one unit test had locked in
the latest-comma split and are updated.

**Breaking at `=` is chosen for balance
([#52](https://github.com/senzing-garage/java-coding-standards/issues/52)).**
0.7.x kept a value on the `=` line whenever its wrapped rows fit,
however lopsided, and broke at `=` whenever they did not, even when
the break made the statement wider. 0.8.0 compares the two shapes:

- **If the value fits on one row after `=`, break at `=`.** This
  replaces any inline wrap of an operator, a ternary, a split
  string, a priority 2b or 3 argument list, or a two-argument call.
  There are two exceptions, both for a short left-hand side
  (measured without indent against the `= value;` line). A balanced
  priority 2 call of three or more arguments stays inline under
  40%, and a dot-aligned method chain stays inline under 50%.
- **Otherwise the value stays on the `=` line** if it wraps cleanly
  there, as before.
- **Breaking at `=` never makes things wider.** When the value
  overflows either way, the break is kept only if it narrows the
  widest row.

```java
// 0.7.1
String recordSource = JsonUtilities.getString(recordObject,
                                              "DATA_SOURCE_CODE");
AsyncResult<TaskResult> result = this.workerPool.execute(
    execTask);

// 0.8.0
String recordSource
    = JsonUtilities.getString(recordObject, "DATA_SOURCE_CODE");
AsyncResult<TaskResult> result
    = this.workerPool.execute(execTask);

// 0.8.0 — unchanged: balanced call or chain under a short left side
Task task = new Task("ACTION", new TreeMap<>(),
                     new TreeSet<>(), groupName, true);
long leaseTime = pooledConnection.getCurrentLeaseHandler()
                                 .getLeaseTimeMillis();

// 0.7.1 — the break buys nothing; the literal overflows either way
IllegalStateException exception
    = assertThrows(
        IllegalStateException.class,
        () -> {
            options.setSQSInfoUri(sqsUri);
        },
        "Should throw IllegalStateException when SQS conflicts with RabbitMQ URI");

// 0.8.0
IllegalStateException exception = assertThrows(
    IllegalStateException.class,
    () -> {
        options.setSQSInfoUri(sqsUri);
    },
    "Should throw IllegalStateException when SQS conflicts with RabbitMQ URI");
```

A block lambda no longer breaks at `=` either (`Task<TaskResult>
execTask = () -> {` stays on one line): the break only pushed its
body right.

Across the corpus, measured on top of the priority 2 change above:

- 784 inline wraps become an `=` break;
- 13 two-call chains move from dot-aligned to one row after `=`;
- 28 statements lose a useless `=` break.

A second pass changes nothing. Checkstyle-visible lines over 80 go
from 1120 to 1128; all eight are trailing `// @highlight` snippet
markers in `sz-sdk-java` demos. The formatter does not count a
trailing comment's width, so those lines were only under 80 before
by accident.

Fixtures `assignment_wrap/09_eq_break_balance`,
`assignment_wrap/10_eq_break_never_widens` and
`method_chain_wrap/30_eq_break_chain_balance` cover the rule.
`assignment_wrap/05` (renamed
`05_declaration_wraps_value_like_assignment`) and
`condition_wrap/09` are updated. `arg_list_wrap/26` and
`method_chain_wrap/25` get inputs the `=` break cannot reach, so
they still test what they were written for. The standards'
"Breaking at `=`" section is rewritten; its old example of a value
kept on the `=` line, `boolean ready = Boolean.FALSE.equals(…)`,
now breaks at `=` and is replaced.

**A trailing `//` comment may run past 80 when the code fits.**
The shared checkstyle `LineLength` rule gains an `ignorePattern`
alternative for a row whose code (outside string and char
literals) ends by column 80 and whose overflow is a trailing `//`
comment. The formatter keeps such a comment beside its row and no
longer measures it: the `=` break decision counted it, so a long
comment could change how the code wrapped, and the chain wrap
reported an overflow that was only the comment. Moving the comment
above the row was considered and rejected; it changes what the
comment appears to describe, and inside a method chain it splits
the chain:

```java
// earlier on this branch: the comment counted, which moved the
// `=` break, and it was still a checkstyle error
JsonObject config = Json
    .createObjectBuilder()
    .add(AbstractSchedulingService.CONCURRENCY_KEY, 1)  // Single thread to force serialization
    .add(AbstractSchedulingService.POSTPONED_TIMEOUT_KEY, 100)
    .build();

// 0.8.0: the layout the code gets without the comment; checkstyle passes
JsonObject config
    = Json.createObjectBuilder()
          .add(AbstractSchedulingService.CONCURRENCY_KEY, 1)  // Single thread to force serialization
          .add(AbstractSchedulingService.POSTPONED_TIMEOUT_KEY, 100)
          .build();
```

(0.7.1 deleted a comment between chain segments; see "Fixed".)

Across the five adopting repositories this clears 25 LineLength
errors, all in `data-mart-replicator` tests, and changes the layout
of that one statement. A row that is only a comment, a `//` inside
a string literal, and code that itself passes 80 are still errors.
Formatter advisories follow the same rule, so a row that checkstyle
accepts this way never draws a warning.

**Javadoc snippet demo code is measured as it is rendered.** The
formatter wrapped `sz-sdk-java`'s demo code to 80 columns from the
left margin, although `{@snippet}` renders it with the region's
indent stripped, and it wrapped rows that carry markup, which
broke the markup: a tag applies to its own row, so after the wrap
it sat on the statement's last row only, where its regex often no
longer matched. 123 tagged rows in the demos were split this way.
Now:

- a statement inside a `// @start region=…` region is measured from
  the indent of its `@start` comment, so the 80 columns are the
  rendered snippet's;
- a row that carries a `@highlight`, `@replace` or `@link` tag
  (trailing, on a block's opening row, or the statement after an
  own-row tag ending in `:`) is never wrapped.

```java
// 0.7.1 — `long.*` matches nothing on the tagged row
long configId = configMgr.registerConfig(
    configDefinition, "Added CUSTOMERS data source");  // @highlight regex="long.*"

// 0.8.0
long configId = configMgr.registerConfig(configDefinition, "Added CUSTOMERS data source");  // @highlight regex="long.*"
```

Formatting `sz-sdk-java`'s demos from before their 0.5.1 adoption,
the rows of rendered snippets that differ from what the authors
wrote (ignoring indentation) drop from 1134 to 377. What remains is
ordinary normalization (Tier 1 `if`, argument lists packed when
they fit, alignment padding removed) and untagged rows wider than
80 in the rendered snippet. Files without snippet markup format
exactly as before: across the 903-file corpus only the demo files
change. The standards' new "Javadoc snippet demo code" section
states the rule; fixtures `snippet_markup/01` to `04` cover it.

**A chain's receiver keeps its first call.** When a method chain
cannot align its dots, the continuation-indent fallback put the
receiver alone at the end of its line, carrying nothing, with every
segment below it. The receiver now keeps its first call on that
line, and only the later segments go one per line:

```java
        // 0.7.1
        followUpScheduler
            .createTaskBuilder(REFRESH_ENTITY.toString())
            .resource(ENTITY_RESOURCE_KEY, followUpId)
            .parameter(RefreshEntityHandler.ENTITY_ID_KEY, followUpId)
            .schedule(true);

        // 0.8.0
        followUpScheduler.createTaskBuilder(REFRESH_ENTITY.toString())
            .resource(ENTITY_RESOURCE_KEY, followUpId)
            .parameter(RefreshEntityHandler.ENTITY_ID_KEY, followUpId)
            .schedule(true);
```

The receiver is still left alone when it and its first call do not
fit on one line together; wrapping the first call's arguments just
to keep it company reads worse. A declaration or assignment still
tries breaking at `=` first, which keeps winning when it lets the
dots align. Across the five adopting repositories 98 statements in
34 files change, each at least one row shorter; no row passes 80
that did not before. The "Method Chains" section states the rule;
fixture `method_chain_wrap/32` covers it.

**A chain keeps its dots aligned when a call's arguments must
wrap.** 0.6.0 gave up dot alignment whenever a call in the chain
had to wrap its own arguments, to avoid mixing the two alignment
columns, and fell back to continuation indentation with the
receiver alone. 0.8.0 reverses that: the arguments wrap under their
own `(` and the dots stay aligned, the same two columns a
constructor receiver's arguments already used.

```java
        // 0.7.1
        followUpScheduler
            .createTaskBuilder(REFRESH_ENTITY.toString(),
                               someOtherBuilderArgument,
                               andAnotherBuilderArg)
            .resource(ENTITY_RESOURCE_KEY, followUpId)
            .schedule(true);

        // 0.8.0
        followUpScheduler.createTaskBuilder(REFRESH_ENTITY.toString(),
                                            someOtherBuilderArgument,
                                            andAnotherBuilderArg)
                         .resource(ENTITY_RESOURCE_KEY, followUpId)
                         .schedule(true);
```

Every shape that keeps all the arguments on their call's line is
still tried first. Taken alone, the reversal made 107 statements
taller, aligning dots whose arguments then wrapped where
continuation indentation needed no wrap at all. With those shapes
first, the wrapped shapes are compared by line count, and a call
holding a block lambda or anonymous class keeps continuation
indentation, since its body indents from the statement. Across the
five adopting repositories 18 statements in 7 files change, none
taller. The "Method Chains" section states the rule; fixture
`method_chain_wrap/33` covers it.

**An argument too long for any column no longer costs breaks.** A
name, dotted name or literal that cannot fit within 80 characters
wherever it is placed made the formatter keep breaking in search of
a fit it could not find: it broke at `=`, left the receiver alone,
and moved the argument to a row of its own, flush with the chain's
dots, where it still overflowed. Such an argument now stays where it
starts, and the code around it is laid out as though it fit, so only
its own row passes 80. The advisory names the argument instead of
the wrap engine that gave up:

```java
        // 0.7.1
        long followUpDelay
            = scheduling
                .getJsonNumber(
                AbstractSchedulingService.FOLLOW_UP_DELAY_KEY_THAT_IS_MUCH_LONGER_THAN_BEFORE)
                .longValue();

        // 0.8.0
        long followUpDelay = scheduling.getJsonNumber(AbstractSchedulingService.FOLLOW_UP_DELAY_KEY_THAT_IS_MUCH_LONGER_THAN_BEFORE)
                                       .longValue();
```

The overflowing row is wider than before, since the argument no longer
moves left: across the corpus the 35 affected rows went from a median
of 88 columns to 95, and one
`throw new IllegalStateException("Replicator failed …")` went from 2
rows, the second 91 wide, to one row of 119. They were checkstyle
errors either way, and the fix is in the code (a shorter name, a local
variable, or `CSOFF`/`CSON`). Across the five adopting repositories 29
statements in 14 files change, each at least one row shorter, and the
number of rows past 80 is unchanged. The new "An argument too long for
any column" section states the rule; fixture `arg_list_wrap/28` covers
it, and `condition_wrap/09`, whose long string no longer moves, is
updated.

**A single call breaks before its `.` when nothing else fits.** A
call with one `.` (`name.m()`, `this.x.m()`) that did not fit even
with its arguments wrapped was left on one row past 80, because only
chains had a break before `.`. It now breaks there, the method one
indent in, when that fits:

```java
        // 0.7.1
        this.inProgressFollowUpCount.decrementAndGet();

        // 0.8.0
        this.inProgressFollowUpCount
            .decrementAndGet();
```

(Shown at the statement's real depth, 40 columns in, in
`data-mart-replicator`'s `AbstractSchedulingService`.) A declaration
or assignment still breaks at `=` first when the call then fits on
one row. The break applies only to a call that is a whole statement,
a `return` value or the value after `=`: as an operand or argument,
the enclosing wrap measures the call at many positions and must see
it overflow to wrap around it, and an earlier attempt that broke
there too made 30 statements taller.

When even the break does not fit, the call now gets a "method call"
advisory measured on the whole row, naming the break that was tried.
Before, the receiver's "field access" advisory fired instead: it
measured only the receiver (82 for a 95-column row) and said there
was nowhere to break. A call with a short receiver and a long method
name fired nothing. Across the five adopting repositories 2
statements change, both now within 80, and the 2 misleading "field
access" advisories are gone. The "Method Chains" section states the
rule; fixture `method_chain_wrap/34` covers it.

**A method's name moves below a long return type.** When a long
return type and a long method name filled the first line, wrapping
the parameters freed nothing, so the header stayed past 80 with an
advisory. The name now starts a continuation line single-indented
from the declaration, and the parameters wrap from there by the
usual priorities (the new parameter priority 4):

```java
    // 0.7.1
    public static SortedMap<SourceRelationKey, SortedSet<String>> getRelatedSources(
            SzResolvedEntity entity)

    // 0.8.0
    public static SortedMap<SourceRelationKey, SortedSet<String>>
        getRelatedSources(SzResolvedEntity entity)
```

When the return type alone does not fit, its type arguments wrap one
per line under its `<`. Across the five adopting repositories this
clears all 12 method headers that overflowed, all in
`data-mart-replicator`, and changes nothing else. Two are test
methods whose names alone nearly fill the line, which now put
`public void` alone on the first line; a shorter name is the better
fix. The "Parameter Placement" section states the rule; fixture
`method_decl_wrap/10` covers it.

**US spelling, the rest of it.** 0.7.1 corrected the seven British
spellings 0.7.0 introduced; twelve older ones remained, in earlier
CHANGELOG entries and in formatter and test comments (`generalising`,
`normalising`, `honour`, `labelled`, `cancelling`, `defence`,
`materialise`, `parametrisations` and their forms). No formatter
change. As 0.7.1 noted, cspell does not catch most of these, so they
were found by searching for British word endings directly.

**Dependencies.** `tree-sitter` 0.26.0 → 0.26.1 (with
`GRAMMAR_VERSION` to match) and the test requirement `pytest>=9.2.0`.
Formatting the five adopting repositories under 0.26.0 and 0.26.1
gives byte-identical output. Re-install with
`pip install -r tooling/scripts/requirements.txt`; the pin test fails
against an older installed `tree-sitter`. `tree-sitter` 0.27.0 is
newer but was inside the 21-day Dependabot cooldown at release.

### Fixed

**A method reference with a type witness lost its method name.**
`String::<T>valueOf` was written as `String::<T>`, and `Foo::<T>new`
as `Foo::<T>`: only the first named part after `::` was emitted, and
the `new` keyword of a constructor reference is not a named part at
all. The result was invalid Java and no comment was lost, so the
comment-loss guard could not catch it; formatting the file again
then refused it as a parse error. Every token after `::` is now
emitted. Present since the formatter's first release.

**Boolean conditions no longer pack an operator after a wrapped
operand, and no break lands level with its own row.** Three related
defects, found in `data-mart-replicator`'s line-length sweep:

- A boolean chain's priority 2 (the rest of the chain on one
  continuation row) was accepted even when an operand wrapped inside
  that row, so the next `&&`/`||` followed the wrapped operand's
  tail mid-row. Five `equals()` methods read like this:

  ```java
          // 0.7.1
          return Objects.equals(this.dataSource, other.dataSource)
              && this.entityCount == other.entityCount && this.recordCount
                  == other.recordCount && this.unmatchedRecordCount
                  == other.unmatchedRecordCount && Objects.equals(
                      this.crossSummaries, other.crossSummaries);

          // 0.8.0
          return Objects.equals(this.dataSource, other.dataSource)
              && this.entityCount == other.entityCount
              && this.recordCount == other.recordCount
              && this.unmatchedRecordCount == other.unmatchedRecordCount
              && Objects.equals(this.crossSummaries, other.crossSummaries);
  ```

- An expression starting partway into a row could continue at the
  column where that row starts (`&& a.compareTo(b)` / `> 0)`), so the
  continuation read as a sibling of the row's leading operator. It now
  continues under the expression's own first operand.
- A developer-wrapped `while` or `synchronized` condition was kept
  verbatim even when its rows ran past 80 (two in
  `AbstractReportsTest`, at 103 and 104 columns). It is now kept only
  while every row fits (a trailing `//` may pass 80, as checkstyle
  allows), and otherwise wraps like a single-row condition. A
  condition holding a comment is always kept as written, since the
  wrap engine cannot place a comment inside an operator chain, and
  draws an advisory when its code runs past 80.

Across the five adopting repositories 17 statements in 13 files
change and 4 rows past 80 are cleared. The "General Continuation
Indentation" section states the rule; fixtures `binary_wrap/09`
and `condition_wrap/13` cover it.

**A block lambda on a chain segment closes under the chain's dots.**
The body and `}` of a block lambda whose `->` sits on a chain
segment's own line were anchored to that line's indent rounded up to
a multiple of 4. When the dots sat off that grid, the body and `})`
landed one to three columns right of them, and a following segment
stepped back left. They now anchor at the segment's `.` exactly, and
blocks nested in the body follow:

```java
        // 0.7.1
        entityDelta.getOldRelatedEntities()
                   .keySet()
                   .forEach(relatedId -> {
                        followUpOnEntity(followUpScheduler, followUpSet,
                                         entityId, relatedId);
                    });

        // 0.8.0
        entityDelta.getOldRelatedEntities()
                   .keySet()
                   .forEach(relatedId -> {
                       followUpOnEntity(followUpScheduler, followUpSet,
                                        entityId, relatedId);
                   });
```

The spec said the `}` goes where the surrounding statement starts,
which was never true for a chain segment; the "Block body brace
placement" section now states both anchors. Across the five adopting
repositories 5 statements in 3 files change, none taller. Fixture
`method_chain_wrap/23` is updated.

**Constructor parameters never wrapped.** The parameter placement
priorities apply to methods and constructors alike, but only methods
checked their header against the limit. A constructor's parameters
stayed on one row however long, with no advisory, and a
developer-wrapped list was kept as written even when it ran past 80:

```java
        // 0.7.1
        public TestMessageConsumer(int dequeueCount, long dequeueSleep, long visibilityTimeout, List<Message> messages)

        // 0.8.0
        public TestMessageConsumer(int             dequeueCount,
                                   long            dequeueSleep,
                                   long            visibilityTimeout,
                                   List<Message>   messages)
```

Across the five adopting repositories this clears all 10 constructor
headers past 80, all in `data-mart-replicator` tests. Fixture
`method_decl_wrap/11` covers it.

**A lone operator-expression argument moved to its own row when the
`)` did not fit.** Laying the argument out after the `(`, the
expression did not know a `)` followed it, so it kept its last
operand on a row the `)` then pushed past 80. The whole shape was
rejected and the argument moved to a row of its own, leaving the
call name alone above it:

```java
// 0.7.1
fail(
    "Unexpectedly succeeded in adding record: " + testData);

// 0.8.0
fail("Unexpectedly succeeded in adding record: "
     + testData);
```

The argument now starts after the `(` whenever that fits with the `)`
reserved, every continuation row is an operator under the argument,
and it takes no more rows than the argument on its own row. When the
rows must be lopsided, the leading row carries the weight. Across the
five-repo corpus 31 statements change in 17 files, none grows, and no
row newly exceeds 80.

**A block lambda's body could flip its chain's layout on every
other save.** When a method chain checked whether a shape fit, it
charged the statement's trailing `;` to every row, including the
rows of a block lambda's body. An 80-column row in the body (legal
on its own) therefore counted as overflow, and the chain switched to
a dot-aligned shape that pushed the whole body 16 columns right and
wrapped most of it. The next save saw the now-wrapped body, found
everything fit, and put the chain back on one row:

```java
// first save (0.7.1)
scheduledTask.getBackingTasks()
             .forEach(task -> {
                    TaskGroup taskGroup = task.getTaskGroup();

// second save
scheduledTask.getBackingTasks().forEach(task -> {
    TaskGroup taskGroup = task.getTaskGroup();
```

Only the row still open is now charged the trailing context; a
finished row may use all 80 columns. Relatedly, the statements inside
a block lambda were charged the enclosing call's `);` reserve, so
they wrapped a column or two earlier than the same statements in a
plain block. They now format exactly as they would in a plain block.
Across the five-repo corpus every file is now stable on a second
pass (`AbstractSchedulingService` in data-mart-replicator was not),
43 files change (90 of 114 changed places get shorter), and no row
newly exceeds 80.

**The formatter deleted comments in control-statement headers and
between method-chain segments.** Each of these emitters wrote its
construct from grammar fields only and skipped the comments sitting
between them, so the comments were silently removed:

- a comment between a header's `)` and its `{` in `if`, `for`,
  enhanced `for`, `while`, `switch`, `synchronized`, `try` and
  try-with-resources;
- a comment after a clause of a `for` header;
- a trailing or own-line comment between method-chain segments.

They are now kept where they were written. A header that carries a
comment takes the Allman brace, a `for` header with a clause comment
puts one clause on each row, and a chain with comments puts one
segment on each row (its shape is chosen with the comments left
out, as for a statement's trailing comment):

```java
// 0.7.1
for (String record = engine.getRedoRecord();
     record != null;
     record = engine.getRedoRecord()) {

builder.add(DELAY_KEY, 50)
       .add(CONCURRENCY_KEY, 1)
       .build();

// 0.8.0
for (String record = engine.getRedoRecord();  // @highlight regex="record.*"
     record != null;
     record = engine.getRedoRecord())  // @highlight regex="record.*"
{

builder.add(DELAY_KEY, 50)  // short delay so tasks get picked up
       .add(CONCURRENCY_KEY, 1)  // single thread to force serialization
       .build();
```

A comment after a branch's `}` and before `else` (`} // note`) stays
beside the `}`, and `else` starts the next row, since a `//` comment
ends the row. Two rarer positions are refused, leaving the file
untouched, instead of being dropped: a comment between `else` and its
branch, and one between a single call's receiver and its `.`. The same
`} // note` before `catch`, `finally` or a do-while's `while` is
refused by the comment-loss guard below.

Across the five-repo corpus, 16 comments were lost this way: 2 Javadoc
snippet `@highlight` tags in sz-sdk-java (0.5.1 adoption) and 14 chain
comments in data-mart-replicator's 0.7.1 adoption working tree. With
the fix, 903 corpus files format with exactly those 5 files changing.

**A guard now refuses to write output that lost comment text.**
`format_source` compares the words of every comment in the input
with those in the output (re-flow changes only whitespace and comment
markers, so words must all survive) and raises `CommentLossError` if
any are missing. `format_file.py` reports it as an error, exits 1 and
leaves the file unchanged. It is the backstop for any position still
unhandled.

- New fixtures `comment_preservation/11_method_chain_segment_comments`,
  `12_control_header_side_comments` and
  `13_for_header_clause_comments`.

**A priority 2 call line ending in column 80 dropped the whole list
to priority 3.** The statement's `;` was reserved on the call line
as well as on the continuation line, so a call line whose trailing
comma landed in column 80 was rejected and the list fell to one
argument per line (or to priority 2b), although the `;` never lands
there. The reserve now applies to the continuation line only:

```java
// 0.7.1
this.ids = Set.of(entityId1,
                  entityId2,
                  … one per line …
                  entityId7);

// 0.8.0
this.ids = Set.of(entityId1, entityId2, entityId3, entityId4,
                  entityId5, entityId6, entityId7);
```

**A concatenation with an operand too long for any row is no
longer exploded one operand per row, and the closing `)` is
counted.**

When a wrapped concatenation could not fit because one operand (a
long string literal) is wider than any row, the formatter fell back
to one operand per row. That never removed the overflow, since the
literal's own row still overflowed, so the chain only got taller.
It now keeps the packed layout whenever one operand per row would
overflow as many rows. Likewise an argument's concatenation no
longer moves from its own column to a deeper `block + 4` column
that offers no more room. The overflowing row is still flagged for
a hand split:

```java
// 0.7.1 — at a 24-column indent: 11 rows, widest 85
assertEquals(
    0,
    (retriedCount2 - retriedCount1),
    "Number of retried operations ("
        + retriedCount1
        + " vs "
        + retriedCount2
        + ") unexpectedly changed for annotated method from "
        + method.getDeclaringClass().getSimpleName()
        + ": "
        + method.toString());

// 0.8.0 — 8 rows; only the literal's row is over (81)
assertEquals(
    0,
    (retriedCount2 - retriedCount1),
    "Number of retried operations (" + retriedCount1
    + " vs " + retriedCount2
    + ") unexpectedly changed for annotated method from "
    + method.getDeclaringClass().getSimpleName()
    + ": " + method.toString());
```

The packed layout exposed two closers that were never reserved, so
a row could pack to exactly 80 and the closer pushed it to 81: the
`)` after a lone argument when no argument layout fits, and the `)`
that ends a `try (` resource header. The resource's own fit check
had been one column strict, which hid the missing `)` on one-row
headers; it is now exact, so a header of exactly 80 still fits.
Fixtures `binary_wrap/07`, `binary_wrap/08` and `allman_braces/22`.

**A wrapped single-resource `try (` header puts its `{` on its own
row.** The standards already required this for any multi-line try
condition, but the formatter applied it only to several resources.
A single resource that wraps, at `=` or inside its value, now gets
the Allman brace like a wrapped `if`:

```java
// 0.7.1
try (InputStream is
         = cls.getResourceAsStream(POM_PROPERTIES_PATH)) {
    props.load(is);
}

// 0.8.0
try (InputStream is
         = cls.getResourceAsStream(POM_PROPERTIES_PATH))
{
    props.load(is);
}
```

Once the header wraps, only the `)` follows the resource on its row,
so the resource is laid out against that alone rather than against
`) {`. Charging the two columns no row carries judged a 79-column row
81, which drew a false advisory and broke the header at `=` when the
value fitted after it. Fixture `allman_braces/23`.

**Wrapped operators in an argument stay aligned with the argument
([#53](https://github.com/senzing-garage/java-coding-standards/issues/53)).**

When a binary-expression argument of a multi-argument call wraps,
its `+`, `&&`, `||`, arithmetic and comparison rows stay in the
argument's own column, as in 0.7.1. A lone argument placed on its
own row now does the same. 0.7.1 indented those operator rows +4,
and here, because the literal's row overflowed, also put one
operand per row:

```java
// 0.7.1
throw new IllegalArgumentException(
    "The specified target object does not implement any interfaces "
        + "to proxy.  class=[ "
        + targetObject.getClass().getName()
        + " ], targetObject=[ "
        + targetObject
        + " ]");

// 0.8.0
throw new IllegalArgumentException(
    "The specified target object does not implement any interfaces "
    + "to proxy.  class=[ " + targetObject.getClass().getName()
    + " ], targetObject=[ " + targetObject + " ]");
```

For an argument among siblings, an extra +4 indent was tried
during 0.8.0 and dropped: the leading operator already marks the
row as a continuation, because no argument can begin with one, and
the +4 column put a comparison operator under the `.` rows of a
wrapped receiver chain, as if it were another segment. The
standards now state the rule and the reason. Across the five
adopting repositories the +4 version added 38 rows and 3 new rows
over 80, all string literals sized for the 0.7.1 column. Making
lone arguments flush as well changes about 100 files there.

### Verification

- **The five adopting repositories**, 536 files, formatted with 0.7.1
  and then with 0.8.0: 296 files change, the output is 710 rows
  shorter, rows past 80 outside `CSOFF` regions and demo snippets fall
  from **212 to 162**, and advisories fall from 170 to 139. No parse
  errors, no refusals.
- **Every file settles in one pass.** 0.7.1 had one file needing a
  second; 0.8.0 has none. Each rule change here was also checked for
  idempotency across the corpus when it was made.
- **No comment can be lost silently.** `format_source` raises
  `CommentLossError` when the output's comment words differ from the
  input's, so `format_file.py` leaves the file untouched and exits 1.
- **1368 tests pass**, with 28 new fixtures. Fixtures for the rules
  with guards (the chain-shape order, the single-call scope, the lone
  operator argument) were mutation-tested: each guard, when removed,
  turns its fixture red.
- **`data-mart-replicator`'s adoption tree passes checkstyle**
  (`mvn -Pcheckstyle validate`, BUILD SUCCESS), down from 173 errors on
  0.7.1, once its flagged statements take the 0.8.0 layout and its
  long string literals are split by hand. Most of those errors were
  literals, which the formatter never splits.

## [0.7.1] - 2026-10-21

Bug-fix release. One defect, found while adopting 0.7.0 in
`sz-sdk-java`. Adopters on 0.7.0 should take this before
formatting; adopters on 0.6.0 or earlier can go straight to it.

### Fixed

**An enum constant was measured one column short, and could emit
an 81-column row without warning.**

A constant's trailing `,` or `;` is written by
`_emit_enum_body_members` AFTER the constant itself returns, so
the constant's own wrap engine only avoids an overflow if it is
told the separator is coming. It was not. An argument list could
pack to exactly 80, believe it fit, and then take the row to 81:

```java
// 0.7.0 — 81 columns
SZ_ENTITY_INCLUDE_RECORD_FEATURE_DETAILS(
    SzFlags.SZ_ENTITY_INCLUDE_RECORD_FEATURE_DETAILS, SZ_RECORD_PREVIEW_SET),

// 0.7.1 — the shape 0.6.0 produced, widest row 57
SZ_ENTITY_INCLUDE_RECORD_FEATURE_DETAILS(
    SzFlags.SZ_ENTITY_INCLUDE_RECORD_FEATURE_DETAILS,
    SZ_RECORD_PREVIEW_SET),
```

**Silently.** No advisory fired, because from the engine's side
nothing failed — no cascade reached a warning exit. It had simply
been given the wrong limit. This is the one case where an
over-long row carries no advisory, which is why it reached a
consumer rather than being caught by the advisory channel.

This is a **0.7.0 regression**: 0.6.0 emits the correct shape for
the same input. A declarator already reserves one column for its
`;` the same way; this site was missed when that reserve was
added.

The same missing column under-reported advisory widths by one for
enum constants — an identifier that cannot be split produced a
92-column row and the advisory called it 91. Confirming that was how the
cause was pinned down.

### Changed

**US spelling throughout.** Seven British spellings introduced in
0.7.0 — `modelling`, `behaviour`, `recognise`, `judgement`,
`favour` — are corrected across the CHANGELOG, the standards
document, the formatter and its tests. No formatter change.

They reached a release through two separate gaps, both worth
knowing before trusting spellcheck to catch this class of thing:

- **`CHANGELOG.md` is in this repository's cspell `ignorePaths`**,
  so it is never checked at all. Three of the seven were there and
  were invisible to CI.
- **cspell's dictionary accepts `modelling`, `judgement` and
  `favour`** as ordinary words. The remaining four sat in files
  that ARE checked, and passed anyway.

Only `behaviour`, `recognise` and `behavioural` are rejected by
the dictionary, which is why `behavioural` alone failed
spellcheck repeatedly during 0.7.0 while the others passed
unnoticed. The practical rule: grep the British/US pairs
directly, because a green spellcheck does not mean US spelling.

### Verification

- **Three of the 504 trial files change.** Lines over 80 fall from
  1557 to **1556**; the corpus is 7 lines shorter; advisories stay
  at 289; convergence is unchanged (the same single file needs a
  second pass and settles on its third); no parse errors, no
  refusals.
- Only one of the three is an overflow fix. The other two —
  `SzReplicatorOption.java` and `SzGrpcServerOption.java` — change
  shape because the engine now picks its tier on correct
  information. Both become more compact and neither overflows.
  Expect that diff when adopting.
- One fixture and five unit tests. Five of the six go red when
  the fix is reverted — the sweep among them — including a sweep across constant-name
  widths, so the invariant is pinned rather than one example. A
  single case would pass against a formatter that merely happened
  to break differently.
- Both arms are covered. `,` and `;` are written from two arms of
  the same `if`, and the reserve has to serve both, so the packed
  constant is tested in the middle of an enum and again as its
  last member. The sixth test is a control: a constant carrying a
  class body passes with or without the fix, which is the point —
  it shows the reserve does not disturb a shape that was already
  correct.

## [0.7.0] - 2026-10-19

Formatting release. Started as a bug-fix pass over defects
surfaced by running 0.6.0 across four consumer source bases,
and grew into a minor release: it adds normative rules to the
standards document, removes two behaviors that document had
described, and reformats 362 of the 504 files in the trial
corpus. Adopters should expect a substantial reformat commit
when they bump the pin, and should bump it on its own commit
for that reason.

**New rules in the standards document.** The nested-call wrap
(rules 1-3), argument-list priority 2b, enhanced-`for` header
wrapping, and "if an argument breaks, the argument list
breaks" are all newly specified, along with a list of shapes
the formatter will no longer produce. Wrapped parameter lists
now generate the type/name column alignment the document has
always required but the formatter never produced, and record
headers run the wrap cascade the document already described.

**Behaviors removed.** Source preservation's width-based
fallback is gone, so the formatter no longer defers to an
author's multi-row layout except where reflow would corrupt it
(interleaved comments, `CSOFF` regions). The 0.6.0 factory-chain
tier is gone. Two argument shapes 0.6.0 produced are now
unreachable by design.

The headline correctness theme is that layout decisions no
longer read layout. Four separate defects in this release came
from a predicate consulting how the source happened to be
written — which the formatter then rewrites, so the answer
changed on the next pass. Files needing a second pass to settle
fall from 26 to 1, and nothing in the corpus now fails to
converge at all.

A note on reading the rest of this entry: the per-change sections
below quote the corpus figures **as they stood at that change**,
because the cost of each decision is only legible against what
preceded it. Those are not the release's totals. The final numbers
are in "Verification" at the end, and where a mid-release figure is
likely to be mistaken for one it is marked.

### Nested-call wrap

A call embedded in another expression — as a positional
argument of another call, or as the receiver of a method chain
— now wraps by three rules (see the "Nested-call wrap" section
of the standards for the full statement):

- **Rule 1** — when a call's sole argument is itself a method
  invocation that cannot stay on one line, break before it so
  it lands at single indentation from the enclosing call's
  line start.
- **Rule 2** — within an embedded call's own argument list,
  the priority 2 two-line comma-packed tier is skipped; the
  cascade goes P1 → P3 → P4. Applies regardless of the
  enclosing call's argument count.
- **Rule 3** — chain segments following an embedded call emit
  one per line, anchored at the chain's own start column + 4
  rather than at the enclosing statement's indent (which
  orphaned the tail far to the left of its chain). Unlike rule
  2, this one is NARROW: it governs the tail only when the
  chain is the **sole** argument of its enclosing call — the
  position rule 1 has already broken onto its own line. A chain
  that is one of several arguments keeps its ordinary
  dot-aligned tail.

Before:

```java
        reportUpdates.add(builder(DATA_SOURCE_SUMMARY, ENTITY_COUNT,
                                  source, entityId)
            .records(-1)
            .build());
```

After:

```java
        reportUpdates.add(
            builder(DATA_SOURCE_SUMMARY, ENTITY_COUNT, source, entityId)
                .records(-1)
                .build());
```

Two layouts are now deliberately unreachable: the enclosing
call left inline with the inner argument list paren-aligned
beneath it, and the first chain segment hung off the inner
call's closing paren with later segments dot-aligned under it.
Both required ranking two candidate continuation columns
against each other, and that ranking is not stable across
passes — it is the mechanism behind the
`builder(...).records(-1).build()` oscillation reported
against 0.6.0. Selection is now a single monotone
"did the nested call stay on one line" test.

`object_creation_expression` (`new Foo(a, b)`) counts as a
call for these rules; it owns an argument list and reads
identically at a call site.

A chain that is one of several arguments and whose receiver is
a plain identifier is not treated as embedded — its
dot-aligned form reads well and is retained.

An **expression-bodied lambda is transparent to rule 2**. The
embedded test previously stepped exactly one parent up from the
call, and a lambda interposes itself there; the greedy tiers
therefore survived in `assertThrows(Ex.class, () -> call(a, b,
c))` even though the reader has to track the enclosing call
just as much as in `assertThrows(Ex.class, call(a, b, c))`.
Curried lambdas (`a -> b -> call(…)`) resolve to whatever
encloses the outermost lambda.

Before:

```java
        assertThrows(
            NullPointerException.class,
            () -> new SzReportUpdate(SzReportCode.DATA_SOURCE_SUMMARY, null,
                                     100L));
```

After:

```java
        assertThrows(
            NullPointerException.class,
            () -> new SzReportUpdate(SzReportCode.DATA_SOURCE_SUMMARY,
                                     null,
                                     100L));
```

**Rules 1 and 3 keep their own one-step tests** and do not see
through a lambda: rule 1 gates on the sole argument itself being
a call, which a `lambda_expression` is not, and rule 3 gates on
the chain's parent being an argument list, which a lambda
displaces. So `add(() -> builderFor(a, b).records(-1).build())`
gets rule 2's single column but still leaves its chain tail at
the statement indent. That **tail placement** is what is
unchanged — 0.6.0 put the tail in the same column. (In this
particular example rule 2 was already reaching the inner call
through the chain-receiver branch, so its argument list is not
what the lambda traversal changed; the example is here to show
the tail.) Extending rules 1 and 3 through lambdas is a separate
change, and remains deferred.

A **block-bodied lambda remains opaque**, and deliberately so:
its statements stand at their own indent and share their line
with no enclosing construct, which is exactly the condition
that makes the greedy tiers readable. Fixture
`nested_call_wrap/09_block_lambda_body_keeps_greedy` locks
that boundary.

Across the 504-file trial corpus this changed 12 files and
added 77 lines, with no movement in lines over 80, advisory
count, or convergence.

### Class and interface body trailing comments

`_emit_class_body_members` and `_emit_interface_body_members`
now attach trailing side comments, matching the method-body
iterators. A `//` comment on the same source row as a field's
`;` or a method's `}` stays inline; 0.6.0 moved it to its own
class-body-level line.

### Single-argument block-bodied lambdas

The single-argument cascade's priority 1 fit check no longer
counts line widths from inside a block-bodied lambda's body.
The body owns its own indent decisions, so a pre-existing
over-80 line inside it was rejecting P1 and forcing a break
before the arrow — which pushed every body line 4 columns
deeper and created new overflows. `sz-sdk-java-grpc` had 22
idiomatic `this.performTest(() -> { … })` calls rewritten this
way by 0.6.0.

### Pack-all-or-nothing for method chains

Removed the 0.6.0 "P1F" factory-chain tier, which packed receiver +
factory + the FIRST CHAIN SEGMENT onto line 1 whenever the receiver
was a PascalCase identifier and the chain had three or more
segments. The all-on-one-line shape is only available when the
WHOLE chain fits; once it does not, the break belongs at the first
chain continuation dot, not wherever 80 characters ran out. The old
tier also made the same idiom render two different ways depending
on whether segment 1 happened to fit:

```java
        this.env = SzCoreEnvironment.newBuilder().instanceName(x)
                                                 .settings(y);
```

now:

```java
        this.env = SzCoreEnvironment.newBuilder()
                                    .instanceName(x)
                                    .settings(y);
```

Chains fall straight through to P2F. The same-method greedy tier
(`sb.append(a).append(b)`) is unaffected — that density is
deliberate. Across the four trial trees this shape drops from 73
sites to 24, and the 24 remaining are all same-method chains.

### Arguments that wrap get their own line

Neither priority 1 nor priority 2 previously rejected a shape where
an argument was packed onto the call line and then wrapped
internally. Every emitted line stayed under the cap, so the width
check passed and a partial break committed — the layout the
"Anti-pattern" section of the standards forbids:

```java
        assertThrows(IllegalStateException.class, () -> mapB.put("key2",
                                                                "val2"));
```

Both tiers now reject an ordinary argument that had to wrap, which
leaves it room to render whole one line down:

```java
        assertThrows(IllegalStateException.class,
                     () -> mapB.put("key2", "val2"));
```

Arguments that inherently own multiple rows are exempt, so
`performTest(() -> { … })` keeps priority 1. The exempt forms are
block-bodied lambdas, text blocks, anonymous classes and switch
expressions — see "Exemptions from that rule that were not firing"
below, which is where the last two joined the list and where the
text-block test turns out never to have fired. The exemption tests
only structural properties of the node and deliberately never
consults the source layout: doing so
makes the answer depend on whether an earlier pass already wrapped
the argument, which oscillated
`arguments(Rectangle.class, Set.of(…), …)` between two shapes on
alternate passes.

### The argument-breaks rule now holds for a single argument too

The rule above was enforced at the multi-argument cascade's
priority-1 commit check, and separately when a lone argument was
itself a call. Every other single-argument shape reached a cascade
that measured line width and nothing else, so an argument that
wrapped internally still committed at priority 1 whenever its lines
happened to land under the cap — reproducing the partial break the
rule exists to reject, one argument at a time:

```java
        theCollection.forEach(element -> element.someLongMethodName(
            firstArgument,
            secondArgument,
            thirdArg));
```

The inconsistency was visible from the outside: `foo(bar(a, b, c))`
already broke before its argument, while `foo(x -> bar(a, b, c))`
did not. Expression-bodied lambdas, ternaries and casts all fell
through. Escalating gives the argument a column of its own:

```java
        theCollection.forEach(
            element -> element.someLongMethodName(firstArgument,
                                                  secondArgument,
                                                  thirdArg));
```

On its own this moves 20 of the 504 corpus files and costs four
lines; the two exemption fixes below then reclaim five, so the group
lands one line below where it started, still at 20 files. Lines over
80 (1571), advisory count (289) and convergence (one file needing a
second pass, none a third) are unchanged throughout, and the
named-node sequence of every one of the 504 files is identical
before and after — the whole group is layout-only.

Two cases are left slightly worse rather than papered over. Where
the escalated column is no roomier, the argument still wraps and a
line has been spent for nothing; and in one shape out of 252
generated — a sole cast argument — the escalated form is a column
WIDER than the priority-1 form it replaced, 81 against 79, so it
trades a partial break for an over-long line. An advisory fires, no
corpus file hits it, and the multi-argument cascade has always
behaved this way, so the inconsistency would be in special-casing
it. Choosing between the two columns by
which one fits is exactly the comparative probe this release removed
from the chain cascade for making output depend on the previous
pass, so the monotone "did it wrap" test is kept and the residual
case accepted.

### Exemptions from that rule that were not firing

Generalizing the rule to every single-argument shape means anything
that inherently owns its rows but is missing from the exemption list
now escalates instead. The first two below are pre-existing bugs the
change surfaced; the third is a gap the generalization itself opened.

A **text block** never qualified as owning its rows, because the
check tested for a `text_block` node type and tree-sitter-java has
none — a text block parses as a `string_literal` with `"""`
delimiters. The dead test made a trailing text block look like an
argument that had wrapped, so the whole list escalated:

```java
        engine.addRecord(SzRecordKey.of(PASSENGERS, "ABC123"),
                         """
            {
                "NAME_FULL": "Joe Schmoe"
            }
            """);
```

It now stays on the call line, which is both idiomatic and what the
exemption always claimed to do:

```java
        engine.addRecord(SzRecordKey.of(PASSENGERS, "ABC123"), """
            {
                "NAME_FULL": "Joe Schmoe"
            }
            """);
```

**Redundant parentheses** hid the argument underneath them, so
`((k, v) -> { … })` was not recognized as the block-bodied lambda it
is and the body was pushed a level deeper for a paren the author
merely happened to type. All four structural tests of a sole
argument now ask their question of the expression rather than of the
punctuation around it — the row-owning test, the block-bodied-lambda
carve-out that exempts a lambda body from the enclosing fit check,
the nested-call rule, and the single-argument binary test that
drives spec C6 paren-alignment. Emission is untouched; only the
decisions move. This also removed a copy of the same unwrapping loop
that had been written inline at one of the call sites.

The last of those mattered in its own right: `log(("a" + x + "b"))`
and `log("a" + x + "b")` were paren-aligned identically before this
release, and only the first of them stopped being so once the
escalation rule arrived. Unwrapping keeps them together.

The carve-out was the one that mattered most: a parenthesized
block-bodied lambda with an over-long body line forfeited its
exemption, failed the width check and escalated, pushing the whole
body deeper — exactly the pathology the exemption exists to prevent.
Each of the four unwrap sites is individually corpus-neutral, which
is a property of them covering each other rather than of the corpus
lacking the construct: `EntityDelta.java` does contain a
parenthesized block-bodied lambda, and it moves if the whole group
is reverted. Closing the gap therefore costs nothing to ship and
leaves no half-fixed bug class.

A **switch expression** was never in the exemption list at all. That
did not bite before this release — HEAD and 0.6.0 both leave a sole
`map.put(switch (k) { … })` argument alone — but the generalization
above would have made it escalate and take its whole body a level
deeper. It is brace-delimited and self-closing,
exactly like an anonymous class, and is now exempt. The exemption
is not confined to sole arguments — like the other three it also
stops a switch expression forcing a multi-argument list to break,
which is the same treatment block lambdas and anonymous classes
already get in that position. Measured across all 504 files it
changes nothing, because no corpus file passes one to a call at
all; it is here because the generalization would otherwise have
shipped a regression waiting for the first consumer to write one.

An **array creation with an initializer**
(`main(new String[] { … })`) looks like the same shape and is
deliberately NOT exempt. This is a decision, not a postponement:
no later work makes the array eligible.

The exemption is for arguments whose multi-row-ness is *inherent*.
A block lambda, an anonymous class and a text block cannot be put
on one line. `new String[] { a, b }` can. It spans rows only
because something wrapped it, which is precisely the case the "if
an argument breaks, the list breaks" rule exists to catch, so the
array never qualified in the first place.

All five affected corpus files were reviewed one at a time and the
current shape was preferred in five cases out of five, including a
long array whose elements wrap either way.

Two things that are true of the array are worth recording, because
both read as arguments for exempting it and neither is. The node to
test would be `array_creation_expression`: `array_initializer` is
its `value` child and never appears in argument position at all, so
an exemption written against that name would be dead code — the
very trap the text-block fix above just sprang. And exempting it
would improve the sole-argument case while regressing
multi-argument calls, where the initializer body indents from the
line start rather than from the construct, landing at column 12
beneath an argument that begins at column 28. That column is a
separate defect in array emission, tracked for 0.8. Fixing it would
remove the second objection; it would not touch the first, which is
the one that settles the question.

### Once one argument breaks, every later argument takes its own line

Priority 1 broke before an argument only when the argument
_immediately_ before it had gone multi-row. So a block-bodied lambda
followed by two short arguments put the first on its own line and
then packed the second onto it — the shape 0.7.0 emits:

```java
        register(() -> {
            doSomething();
        },
                 firstValue, secondValue);
```

The condition is now sticky: once any argument has spanned rows,
every argument after it gets its own line.

```java
        register(() -> {
            doSomething();
        },
                 firstValue,
                 secondValue);
```

A text block reaches the same code path once the exemption above
lets it keep priority 1, which is why the two changes ship
together.

One argument per line is what the standards document has always
specified for text-block arguments, and what 0.6.0 produced. The
exemptions above would otherwise have regressed it, because a text
block that no longer forces the list to break leaves priority 1 in
charge of what follows it. No corpus file changes.

### Re-indenting a text block no longer changes what it prints

The most serious defect found in this release's review rounds. It is
**not** new in this release — `_emit_text_block` is byte-identical
to 0.6.0's, and 0.6.0 ships it — but the argument-column work
here widened the set of code that reaches it, until the fix below.

`_emit_text_block` shifts a text block so its closing `"""` reaches
the target column. A uniform shift is safe — JLS 3.10.6 strips the
minimum leading whitespace across the non-blank content lines _and_
the closing delimiter's line, so moving them together moves that
minimum too. But when a leftward shift would take a line past column
0, the emitter clamped that one line and let its neighbors travel,
which silently rewrites the string:

```java
        // source — prints "AAAA\n    BBBB\n"
        String s = go("""
AAAA
    BBBB
                """);

        // 0.7.0 before the fix — prints "AAAA\nBBBB\n"
        String s = go("""
AAAA
BBBB
            """);
```

The four-space indent of `BBBB` is gone. That is a change to program
behavior, not to layout.

In this particular shape — a text block as a call's sole argument —
0.6.0 escapes, and not because of anything the re-indenting code
does. It never runs: instrumenting `_emit_text_block` shows 0.6.0
calling it **0 times in 216** shapes for each of the three argument
positions and **216 of 216** for assignment, because in argument
position 0.6.0 emits the list through source preservation instead.
So the escape is about which positions reach the emitter, not about
which direction it shifts. Put the same text block on the right of
an assignment and 0.6.0 corrupts it exactly as 0.7.0 did before
the fix,
both printing `AAAA\nBBBB\n` — and 0.6.0 still does, which is what
this fix ends.

The clamp rested on a comment asserting that "the compiler will
reject any source where a content line is indented less than the
closing `"""`". It does not — the delimiter is one participant in
the incidental-whitespace minimum, not a floor beneath the content,
so such a block compiles and is meaningful. A leftward shift is now
capped at the smallest indent actually present: the closing `"""`
lands short of its target column when it has to, which is a layout
compromise, where changing what the program prints is not.

Measured by compiling and running every variant on JDK 21 — two
content lines and the closing delimiter at each of columns
0/4/8/16/24/32, in four syntactic positions, 864 blocks per
formatter:

| text block in… | 0.6.0 (released) | 0.7.0, before fix | after |
| -------------- | ---------------- | ------------------- | ----- |
| assignment     | 62/216           | 62/216              | 0/216 |
| sole argument  | 0/216            | 62/216              | 0/216 |
| last of two    | 0/216            | 62/216              | 0/216 |
| first of two   | 0/216            | 62/216              | 0/216 |
| **total**      | **62**           | **248**             | **0** |

Only the first column has ever been released: `0.6.0` is the current
tag and `main`'s formatter is byte-identical to it. The middle column
is 0.7.0 immediately before the fix, so the rise from 62 to 248
was never in anyone's hands — it appeared and was removed inside this
release. What reaches adopters is the first column against the third:
**62 failing shapes in 0.6.0, the version they run before this
release, none after they
bump.**

A second sweep — 4,000 randomly generated blocks per formatter, one
to four content lines at irregular columns up to 48, adding `return`
as a fifth position, repeated over three seeds — agrees on the
shape of the result. 0.6.0 fails in assignment and `return` position
and in no argument position (513-529 hits, none outside those two);
0.7.0 before the fix failed in all five (1,362); the fix fails
in none, on every seed.

So 0.7.0 does not create this bug and does not ship it. 0.6.0
already corrupts a text block assigned to a variable or returned
directly, and still does; what this release's argument-column
changes briefly added, before the fix below, was the three call
positions. The
ratio between the two depends entirely on which shapes a grid
happens to contain, so no multiplier is quoted here.

No corpus file is affected — no text block in the 504 files has
content left of its delimiter — which is why a defect this old
survived every corpus-based check in the release.

### The standards document's text-block section was self-contradicting

0.7.0 added a rule saying text blocks keep priority 1, without
touching an older section stating that a call containing a text
block "always uses a **priority 4** shape" and "does NOT try
priority 1/2/3 forms". Both cannot hold, and until the exemption
above actually started firing nothing acted on either.

The older section is rewritten to describe what the formatter does,
with all four worked examples re-derived from its output rather than
edited by hand: the text block ends the call line, later arguments
each take their own line, and they align under the call's opening
paren. That last point is a separate correction. The document put
those arguments at +4 from the statement, which is what 0.6.0 did;
somewhere in 0.7.0 they moved to the paren-aligned column, and the
document was never updated to match. The shift is already in this
branch's HEAD, so none of the changes described above cause it; it
is recorded here rather than reverted, because paren-alignment is
what every other argument in the same position gets. The exemption list
is updated in the same pass: it said "two argument forms", while the
implementation has four.

### A chain's receiver no longer dangles at the end of its line

The standards document makes dot-alignment the primary shape for a
method chain and continuation indentation the fallback "if the chain
starts too far right for alignment to fit within 80 characters". The
formatter judged "too far right" at the chain's inline column only,
so a declaration whose value was a chain stranded its receiver:

```java
    String statistic = MATCHED_COUNT
        .matchKey(crossMatchKey.getMatchKey())
        .principle(crossMatchKey.getPrinciple())
        .toString();
```

`MATCHED_COUNT` ends a line carrying nothing. Breaking at `=` first
moves the whole chain one indent from the statement, which is
usually room enough to align after all:

```java
    String statistic
        = MATCHED_COUNT.matchKey(crossMatchKey.getMatchKey())
                       .principle(crossMatchKey.getPrinciple())
                       .toString();
```

A declaration now probes that shape whenever the chain laddered, and
keeps it only when it BOTH stops laddering and fits — so a receiver
long enough to force the ladder from either column keeps the shorter
inline form rather than spending a line to arrive at the same place.
A bare assignment (`x = chain` with no type) takes the same probe,
because this release already holds that `Type x = RHS` and its
reassignment twin must not diverge on whether the left side carries
a type; without it the identical chain rendered two ways three lines
apart.

Ladders that survive in a declaration or an assignment are restraint
rather than oversight, by construction rather than by measurement:
the probe declines only when its own emission ladders too. A chain
in any OTHER position keeps the inline shape whatever it does — the
probe lives in those two emitters and nowhere else.

This was already the documented intent in the code. The comment on
the adjacent `_anchor_escaped` backtrack has always claimed it
yields `= engine.getNativeApi()` with the tail aligned beneath; the
formatter produced the ladder instead, and a golden fixture had
frozen that divergence as expected output.

**31 of the 504 corpus files change; 15 of the 35 files carrying a
stranded receiver are resolved.** Lines over 80 (1571), advisories
(289), total line count and convergence are all unchanged — both
shapes are the same height — and the named-node sequence of every
one of the 504 files is identical before and after.

### A declaration now wraps like its bare-assignment twin

`_emit_assignment_expression` has carried a comment since 0.6.0
saying that `Type x = RHS` and its bare twin `x = RHS` "should
format identically rather than diverging on whether the LHS carries
a type". The invariant was false whenever the value wrapped into a
shape the assignment would have kept inline, and had been since at
least 0.6.0, which renders this exact pair byte-identically to this
release before the fix. That is a statement about this pair and not
about the construct: 0.7.0's own chain-head work moved other shapes
of it on both sides.

The two emitters tested different things. The declarator's first
step required the value on ONE line, so any value that wrapped fell
through to break-at-`=`; the assignment's accepted a multi-row value
as long as every row fit, and kept it inline. Across 108 generated
pairs varying receiver length, segment count, argument width and
name width — 98 of which have a value that wraps — the two settled
on different shapes in 27:

```java
    Object cachedEntity
        = engine.getNativeApi().getEntityByRecordId(dataSource, recordId);

    this.cachedEntityAB = engine.getNativeApi()
                                .getEntityByRecordId(dataSource, recordId);
```

The declarator now admits the same multi-row value, so both render
the second shape and all 108 pairs agree. The other 71 wrapping
pairs never diverged to begin with: the inline shape overflows or
ladders for both members, so both already broke at `=`, and they
still do. It is not the width test alone, though: a value
whose rows all fit may have reached that state by falling back to
continuation indentation internally, which is the dangling-receiver
shape the preceding entry exists to remove. Every row of it is
short, so width cannot see it:

```java
    Object entityForThisRecord = engine
        .getNativeApi()
        .getEntityByRecordId(dataSource, recordId);
```

The inline shape is therefore kept only when the value ALSO left
the ladder and anchor-escape flags clear — the same two readings
the probe in the preceding entry already takes. Anything else falls
to break-at-`=`, which recovers the horizontal space the left-hand
side was spending. Taking the width test on its own reads as an
improvement and is not: it triples dangling receivers across the
corpus, **84 to 275, over 21 files to 42**, while appearing to fix
48 more lines than this change does, because ladder rows are short.
(Counted with the `_dangling_heads` helper in
`TestInlineValueGuardedAgainstLadder` — a row ending in a bare
receiver followed by a row opening with `.` — so the figures are
reproducible from the shipped test.)
A unit test pins that distinction so the cheaper-looking version
cannot be reintroduced.

One narrower divergence was found while reviewing this change and
fixed with it. `effective_max` subtracts the statement's reserve,
which for an expression statement includes the `;`, but only the
final row ever carries that `;`. The assignment charged every row
for it and the declaration charged only the last, so the assignment
was a column stricter. With a block-anchored value — a block lambda,
anonymous class or array initializer, whose continuation rows indent
from the statement and so do not move with the left-hand side — a
first row of exactly 80 characters was accepted by a declaration and
refused by its twin:

```java
    Object xxxxxxxxxxxxxxxxxxxxxxxxxxxxx = someInterface.register((evt) -> {
    this.yyyyyyyyyyyyyyyyyyyyyyyyyyyyyyy
        = someInterface.register((evt) -> {
```

Sweeping left-hand-side widths 30 to 45 over such a value, that was
the only width that still disagreed. The assignment now charges the
reserve to the row that pays it. **No corpus file changes** — real
code does not land a continuation row on the boundary — so the
evidence is the sweep, which a test now runs at every width.

The ladder probe in the assignment emitter is held to the same
reading. It had kept `last_lines_max_width(...) <= effective_max`,
charging the reserve to every row, while the declarator's probe and
the `inline_fits` test beside it charge it only to the row that
carries it. A shape the declarator's probe accepts could therefore
lose the assignment's, parting the twins again at the same boundary.
Nothing reaches it — the two conditions were instrumented and
disagreed on **0 of 504 corpus files and 0 of 10,800 generated
pairs** — and no corpus file changes, so this keeps a comment that
calls the two "the same probe" honest rather than fixing an observed
defect.

Each statement is judged independently. Both flags are reset before
the speculative emission, so no statement reads a neighbor's
answer, and two adjacent declarations may legitimately settle on
different shapes — verified by formatting the same pair in both
orders and comparing byte-for-byte.

**200 of the 504 corpus files change.** Lines over 80 fall from
**1571 to 1562**, no file gains one, and two lose seven and two
respectively. Total lines rise 221,099 to 221,163 (+64); advisories
(289) and convergence (one file needing a second pass, none a
third) are unchanged, as is the dangling-receiver count at 84 across
21 files. The named-node sequence of every one of the 504 files is
identical before and after.

### Four pre-existing defects fixed

All four were surfaced by this release's own review rounds, and all four
reproduce identically at 0.6.0 — none is a regression introduced here.
Three of them do not occur anywhere in the 504-file trial corpus, which
is why they survived four rounds of review.

**Inline argument comments produced Java that does not parse.** The wrap
engine treats every named child of an `argument_list` as an argument, and
tree-sitter exposes a comment as a named child, so a comment between
arguments was counted as one and given a separator:

```java
    // in
    outer.call(inner(alphaValue, /* note */ betaValue), tag);
    // out — does not compile
    outer.call(inner(alphaValue, /* note */, betaValue), tag);
```

Source preservation was already the answer to "the wrap engine has no
concept of an inter-argument comment"; it was gated behind a multi-row
test, so single-row lists fell through. The comment check now runs first.

**Receiver parameters were silently dropped.** `void m(T this, String s)`
emitted as `void m(String s)`. Discarding a bare `T this` is semantically
inert — the construct exists only to host annotations — but discarding an
annotated one is not. They are now emitted verbatim.

**Field access could not break before its dot.** The receiver emitted
under a correct reserve, exhausted its cascade, committed its terminal
candidate, and the field was then appended to a row that was already full,
even though a fitting shape existed:

```java
    int n = methodBeingCalled(
            argumentOne,
            argumentTwo).someFieldNameHere;    // 85 columns
```

Breaking before `.` is already the documented rule. Restricted to a
computed receiver — a call, array index, cast, object creation or
parenthesized expression — because the same node type also spells
qualified names, and a first attempt shredded `java.util.Objects` into
three lines.

**A declaration whose semicolon does not fit is now laid out to fit.**
A value that commits at exactly 80 leaves the `;` in column 81, and the
formatter said nothing: its emit-and-warn exits run while the semicolon
is unwritten and `tail_reserve` does not carry it, so the advisory
measured 80 and declined. Being idempotent, the result survives every
reformat — it takes compliant source and makes it non-compliant,
silently.

Both halves are fixed. The advisory now runs after the `;` is written,
so it measures far closer to what reaches disk — not exactly, because a
declarator-level advisory for the same construct de-duplicates this one away
and the survivor reports one column short. That under-report is
pre-existing and unchanged here. And `_emit_variable_declarator` raises
`tail_reserve` by one **around the value emission only**, so the value's
own wrap engine — argument list, binary chain, ternary — breaks a
character earlier and leaves room for the semicolon.

Reserving the semicolon does move shape selection, not just wrapping:
a value that now wraps a character earlier can satisfy the inline tier
where it previously backtracked to break-at-`=`. One golden file changes
for that reason, `method_chain_wrap/25_field_access_breaks_before_dot`,
which loses a line and a level of indent. Both shapes place the argument
continuations and the chain tail in the same column, so nothing is given
up in exchange.

Raising the reserve only around the value is what avoids the
double-charge that sank an earlier attempt. The cascade's three tier
checks each add their own `+ 1` for the semicolon, but they run after
the reserve is restored and they decide between shapes rather than
constrain wrapping, so the two allowances measure different things and
do not compound.

The four corpus declarations that reported at exactly 81 columns are
gone; 12 still report, at 84 to 85 columns. Those are values the
formatter genuinely cannot place — most often a single over-long token
or literal, whose only remedy is a source change and so outside what an
AST-preserving formatter may do.

The array-initializer right-hand side runs its own cascade and returns
before those four sites, so it needed the reserve independently. Without
it, `private static final String[] NAME = new String[] { … };` emitted an
81-column line and, the result being idempotent, kept it forever. Fixture
`array_initializer/15_array_rhs_reserves_semicolon` locks that.

### A method chain's receiver reserve stopped reading source layout

Fixing the declaration semicolon exposed a separate, pre-existing
defect, and it is the more serious of the two.

`_emit_method_invocation` bumps `tail_reserve` while emitting a chain
receiver, so any wrap engine running inside the receiver accounts for
the trailing `.NAME(ARGS)` it cannot see. That reserve was computed from
the arguments' **first source line**:

```python
    args_first_line = (
        args_text.split("\n", 1)[0]
    )
    trailing = 1 + len(name_text) + len(args_first_line)
```

So `.append(consumerType)` reserved 21 while the same call written as
`.append(\n    consumerType)` reserved 8 — the receiver's layout became
a function of how the arguments happened to be typed. The formatter
mapped each of two layouts onto the other, and a declaration in
`MessageConsumerFactory.java` alternated between them **forever**: a
true two-cycle, not a file that settles on a second pass.

It stayed hidden because the two shapes only diverge when the receiver
is close to the margin. Reserving the semicolon moved this construct
across that line, which is how it surfaced.

The reserve is now `1 + len(name) + 1` — the `.NAME(` that is certain
to follow, with no dependence on argument layout. Two alternatives
were measured and rejected. Collapsing the argument text's line
breaks is layout-independent, but it removes the cap the first-line
rule provided and so over-reserves for arguments that will wrap
anyway: **19 extra advisories with no line-length benefit**, measured
against the 305-advisory baseline in place at the time. (Re-running
that comparison against the shipped code now gives a much larger and
less meaningful gap, because the LineLength-exemption and field-access
advisory changes below moved what an advisory counts.) Normalizing the
text further reintroduces the comma-spacing trap documented in
`building/source-preservation-history`.
On its own the accepted form left both aggregate counts exactly
where they were at the time it was measured — 1573 over-long lines
and the 305 advisories that preceded the LineLength-exemption fix
below — with layout changes confined to 2 files. The unchanged
counts, not output identity, are the evidence that it under-reserves
nothing that mattered.

Fixture `method_chain_wrap/26_receiver_reserve_ignores_arg_layout` locks
it, and goes red if the reserve computation alone is reverted.

### Javadoc indentation is structural

An indented javadoc line is now treated as structure rather than
prose, whatever follows the indent. Authors indent to show
structure — a hanging indent under a list item, a continuation
aligned beneath an introducing phrase — and reflowing those lines
as ordinary prose discarded it.

This also fixes the **last non-converging construct in the trial
corpus**. Paragraph runs split at non-prose lines, so an indented
line divided the prose around it; reflow then rewrote every prose
line to the bare `* ` prefix, erasing the indent that did the
dividing. The next pass grouped the same comment into fewer, larger
paragraphs and reflowed it differently, and the pass after that
differently again — a `package-info.java` in the trial corpus took
four passes to settle. Because a reflowed line never carries an
indent and a preserved line always keeps the one it had, every
line's classification is now the same on pass 2 as on pass 1.

The visible win is that structured javadoc survives. A list whose
markers are HTML-escaped (`&lt;li&gt;` rather than `<li>`) used to
be reflowed as one prose blob, because the escaped text does not
match the `<li>` marker the classifier looks for — merging list
items into each other and splitting them mid-phrase. The indent
alone is now enough to protect it, and that file's list region
comes back byte-identical to what the author wrote.

The trade is honest: those preserved lines keep the author's
widths, so eight lines that the old destructive reflow had forced
under 80 are over it again. They were over 80 in the source, and
the only way to shorten them is to merge list items, which is
wrong.

### Javadoc prose no longer orphans a trailing fragment

Javadoc prose reflow was greedy while `//` comment reflow has been
balanced since 0.6.0, so the same sentence wrapped two different
ways depending on which comment syntax carried it. Both now share
one `_balanced_reflow_words` helper.

Javadoc balances only when greedy actually orphans — a last line of
three words or fewer — because the rule is "pack the first line
tight OR balance the breaks", and packing tight is a perfectly good
answer when nothing is left stranded:

Reflowing the unwrapped sentence
`Implemented to return a diagnostic {@link String} describing this instance.`:

```java
    // 0.6.0
     * Implemented to return a diagnostic {@link String} describing this
     * instance.
    // 0.7.0
     * Implemented to return a diagnostic
     * {@link String} describing this instance.
```

The soft-target rebuild that does this is only reliably better at
two lines; at three or more it can hand the last line MORE than
greedy did, and split an inline `{@link ...}` tag across rows on the
way. Both are now fixed — see the next section. `//` comment reflow
keeps its unconditional balance and is untouched. 95 files in the
trial corpus gain a fixed orphan.

### Five of the six files that needed a second pass now settle on the first

Two more decisions were reading source layout the formatter then
rewrites, so pass 1 answered from the author's layout and pass 2
answered from pass 1's own output. Neither fix changes the fixed
point — both reach it one pass sooner. Lines over 80 (1571) and
advisory count (289) are identical in single-pass and converged
output alike, and the CONVERGED line count is identical at 221,082.
Single-pass output is 8 lines shorter, which is the five Tier 1
collapses (two lines each) less the two `for` escalations (one line
each) — and single-pass is what `format_file.py` runs, so that is the
figure adopters see.

**Basic-`for` headers (2 files).** The single-row path tried the
header on one line and backtracked to the paren-aligned
one-clause-per-line form only when `single_line_header and
header_too_wide`. When a CLAUSE wrapped internally the first
conjunct was false, so the backtrack was skipped and the header
committed in exactly the partial-break shape the standards'
Anti-pattern section forbids:

```java
            for (String line = br.readLine(); line != null; line
                = br.readLine())
```

The escalation now fires when the header overflows **or** any clause
wrapped — the same rule as "if an argument breaks, the argument list
breaks", applied to header clauses:

```java
            for (String line = br.readLine();
                 line != null;
                 line = br.readLine())
```

The old shape was also why those files needed a second pass: the next
run saw multi-row source, took the preserve-the-author's-rows branch,
and produced the correct form.

**Tier 1 brace collapse (3 files).** The collapse was gated on
`not _node_spans_multiple_rows(condition)`, on the reading that an
author who spread a condition over rows wanted the Allman brace a
multi-line condition triggers. But the emitter collapses that
condition onto one line anyway and uses a same-line brace, so the
gate contradicted its own behavior — and being a source read, it
made the answer depend on layout about to be rewritten. Pass 1
declined the collapse and rewrote the condition to one row; pass 2
saw a single-row condition and collapsed it.

The Tier 1 branch already decides by speculatively emitting and
measuring RENDERED widths, so the gate was redundant for
correctness. Removing it flips 5 of the corpus's 1,402 Tier 1
candidates — the gate blocked 70, of which only those 5 fit once
collapsed, and all 5 are what the second pass already produced.
(Counted per distinct `if_statement` node; counting raw predicate
invocations gives 1,586 and 86, because the speculative cascades
revisit nodes.)

**The sixth file is deferred, and its mechanism is not yet
established.** `AbstractSchedulingService.java` carries a
chain-with-lambda where pass 1 breaks `getBackingTasks()` /
`.forEach(task -> {`, pushing the lambda body to column 32 and
forcing everything inside it to wrap; pass 2 packs the chain and the
body fits at a normal indent. Pass 2's output is markedly better, and
the file settles there.

It is layout-dependent — the pristine source and the pass-1 output
share an AST yet format differently — but which read is responsible
has not been pinned down. A predicate trace does diverge inside
`_arg_list_takes_source_preserve_path`, but preservation fires zero
times on this file, so that answer is discarded and cannot be the
cause. Anyone picking this up should start by finding the read whose
result actually reaches a layout decision, and should not assume the
chain cascade is at fault.

Files needing a second pass: **6 to 1** _as of this change_ — 6 is
the mid-release count, not the 0.6.0 baseline, which was 26; see
"Verification" for the release's final figures. Nothing in the
corpus fails to converge.

### Advisories now honor checkstyle's LineLength exemptions

The advisory channel exists so adopters see the shapes the formatter
could not fit. Warning about a line the build will not reject is
noise, and noise in a per-build channel is how the channel stops
being read — which this release already said, while only half doing
it.

`_LINE_LENGTH_EXEMPT_MARKERS` mirrored five of the eight
`ignorePattern` alternatives in `checkstyle/senzing-checkstyle.xml`.
The three it omitted are not plain substrings, so they could not live
in a substring list: `^package.*`, `^import.*` and
`static final.*<.*>`. They are now matched structurally in
`_line_length_exempt` — the two anchored ones with `startswith` on
the raw text, since a `package` keyword occurring inside a line is
not a package declaration.

More consequentially, `_line_length_exempt` was consulted at exactly
one call site, in the javadoc path. Every wrap engine reaches the
advisory through `_fire_wrap_overflow_advisory`, which did not
consult it at all. It now excludes exempt lines from the width
accounting, so the exemption is inherited by every site at once and
an advisory whose only over-long lines are exempt does not fire —
`max_on_disk` stays inside the limit and the existing early return
takes it.

Corpus advisories: **301 to 289**. The exemption suppresses 257
advisory SITES, but most were already being deduplicated away by an
overlapping advisory, so thirteen is the net change. By rule, 250 of
the suppressed sites are a `static final` constant whose generic type
makes the declaration unbreakable and seven are URLs; those are the
only two rules that fire on this corpus. Declaration advisories drop
from 19 to 12, and the widths they report narrow from 84-94 to
84-85 — the `static final` declarations were the wide ones, at 88 and
93 columns. Lines over 80 (1571), total line count and convergence
are unchanged.

### Field access, `for` headers, and a dead preservation path

Five findings from CI's review of the release branch, four in the
formatter and one in the trial checklist.

**A short `for` header was exploded whenever its brace was Allman.**
`_emit_for_statement` decided "was the source header multi-row?" with
`body.start_point[0] != node.start_point[0]` — which is the BODY
BRACE's row, a different question, and true for every Allman-braced
`for` however short its header. So

```java
        for (int i = 0; i < arr.length; i++)
        {
```

skipped the single-line attempt and came out as three paren-aligned
clauses. It also self-perpetuated: the reformatted header really is
multi-row, so the next pass took the same branch. The test suite had
a golden file enshrining the wrong shape, which is how it survived.
The check now measures the header's own span; the Allman decision
keeps the body-row test under its own name, which is what that test
is for.

**~124 unreachable lines removed from the source-preserve path.**
Once 0.7.0 narrowed preservation to the comment and CSOFF cases, the
branch's first act was to re-test exactly those two and return — so
the column-remap logic below it, and its own overflow advisory, could
never run. Verified by poisoning the block and formatting all 504
corpus files: zero reached it. The release notes had been describing
it as live behavior. What it did is recorded in the
`building/source-preservation-history` FAQ.

**`array_creation_expression` is a computed field-access receiver.**
It was missing from `_COMPUTED_RECEIVER_TYPES` despite being a
separately dispatched node, so `new int[computeSize()].length` was
classified as a plain name and the break-before-dot tier declined.

**Field access now advises when it declines.** Both silent exits —
a named receiver with no break point, and "breaking bought nothing,
revert to inline" — committed a possibly-overflowing line with no
advisory, which is precisely the gap the release's own advisory work
closed for parameter lists and javadoc. One corpus overflow that was
previously silent now reports, taking advisories to 289.

**The convergence detector in the trial checklist could not
detect non-convergence.** It committed after every changed pass, so
the working tree was clean when the loop exited and its final
`git diff --quiet ||` check never fired — including for exactly the
oscillating file it exists to catch. It now records why the loop
ended rather than inspecting a tree it has already cleaned.

### Multi-declarator statements charge their real suffix

The declaration semicolon fix raises the reserve by exactly one
around each declarator's value, which is right for the LAST
declarator in a statement — but a statement can hold several joined
by `, `, and a non-last declarator is followed by `, name` for each
one still to come before the `;` ever arrives. So

```java
        int result = someCallThatFillsRightUpToColumnSeventyNineXXXXXXXX(), other;
```

committed its first value at column 79, measured `79 + 1 <= 80`, and
let `, other;` carry the line to 82. Not silent — the statement-level
advisory catches the on-disk width — but avoidable, since the
declarator's own cascade would have broken at `=` had it known what
followed.

The reserve is now charged from the names of the declarators still
to come, which identifiers emit verbatim, so it is a function of the
AST rather than of layout. A later declarator carrying its own
initializer is still under-charged by that initializer's width; that
is the remaining gap, and strictly smaller than charging nothing.

Zero corpus effect — the style does not occur in the 504-file trial
corpus, which is why six review rounds did not surface it. Fixture
`method_decl_wrap/07_multi_declarator_reserves_its_suffix` locks it.

### Advisories report the width that reaches disk

`_fire_wrap_overflow_advisory` de-duplicates when a nested wrap
engine has already fired for the same span, keeping the inner
advisory because it points at a smaller, more actionable piece of
source. But the inner advisory measured BEFORE the outer construct
wrote its own trailing characters, so the surviving number could be
short of what checkstyle sees. A declaration whose `;` lands in
column 87 reported 86, because the surviving declarator-level
advisory had measured without the semicolon.

The de-duplication now carries the larger width across, keeping the
inner line, column and remedy. `FormatterWarning` gained a `width`
field so the comparison does not have to parse the number back out
of the message.

Across the corpus this corrects **48** advisories, and the
under-reporting was not always by one — one case reported 82 for a
92-column line. Counting each advisory against the widest line in
its file, exact matches go from 51 to 85 while the number that
over-state stays put at 44. (That count is a bound rather than a
per-construct measurement: an advisory about a narrow construct in a
file with a wider line elsewhere is counted as under-reporting. The
useful signal is the delta — 34 more exact, none newly over-stating.)

Advisory count, output and convergence are all unchanged; only the
numbers in the messages move.

### A comment in a catch header no longer breaks the code

`catch_type`'s comments are NAMED children in the grammar, so the
emitter collected them as union members and wrote a separator on
each side:

```java
    catch (IllegalStateException | /* why this one */
           | java.io.IOException e) {
```

the Java compiler rejects it — `error: illegal start of type`. The formatter
was turning source that compiles into source that does not, which is
the worst thing a formatter can do. Confirmed with the compiler in both
directions: the hand-written input compiles, the formatted output
did not.

Chasing it turned up two more positions inside the clause, both
silently LOSING the comment rather than corrupting the syntax. A comment before the
parameter is a sibling of `catch_formal_parameter`, which the catch
emitter never looked at. One after the types is a child of that
parameter, where only the type and the name are emitted. Neither
appeared in the output at all.

A comment anywhere inside a catch clause is now REFUSED rather than
rendered. This is conservatism rather than necessity: each position
could be given its own placement rule, and a `//` comment rules out
only the inline form — the author's own multi-row source is valid
Java. What argues against doing it piecemeal is that any position
left unhandled goes on silently dropping the comment, which is the
worse failure. Deleting the comments would also have "fixed" the
syntax, and was rejected on the same principle: a formatter may not
buy valid output with the author's text.

The refusal reaches single-type headers too, and that is where an
adopter is most likely to notice it: `catch (Exception /* why */ e)`
formatted "successfully" in 0.6.0 — the comment was simply deleted
on the way through — and now refuses instead. It is the same silent
loss as the other two positions rather than a new restriction, but
it is the case where a file that used to format no longer does, so
it is called out here rather than left to be discovered.

A refusal is loud, leaves the file byte-identical, and does not fail
the run — the CLI reports it and exits 0 — so an adopter gets one
stderr line naming the file and the remedy while everything else
still formats. It matches how the formatter already refuses
modifiers on a catch parameter. No file in the 504-file trial corpus
has a comment here, so the practical cost is close to zero.

**Still open, and NOT covered by this.** Comments attached to the
enclosing `try_statement` rather than to the catch clause are
outside the refusal's reach and are still silently dropped:
`/* before catch */` between the try block and `catch`, and
`/* pre finally */` before `finally`. Both verified. They are
pre-existing and belong to a different emitter; they are tracked
separately rather than fixed here, so comment loss around
`try`/`catch` is narrowed by this release, not closed.

The refusal is narrow. An ordinary union still formats, and a
comment among the catch BODY's statements is untouched — that is an
ordinary statement comment.

It does reach the SINGLE-TYPE header too, which is an
adopter-visible change: `catch (Exception /* why */ e)` was
formatted by 0.6.0 and is refused now, so a file containing one is
skipped entirely. That is deliberate. 0.6.0 did not handle the
comment, it DELETED it — verified — and the whole point of the
refusal is that losing the developer's text silently is worse than
declining to format the file loudly. The file is left
byte-identical and the CLI prints REFUSED and exits 0.

Seven tests cover it: the three positions, both comment syntaxes,
the narrowness in both directions. Five fail if the refusal is
removed. No corpus file has a comment in a catch header, which is
why this survived to here.

### Javadoc documentation corrections

Two examples in `docs/java-coding-standards.md` did not match what
the formatter produces, and one contradicted the rule stated beside
it. The `### Tag Descriptions` example showed every continuation at
one shared column, while the rule above it — and the formatter —
align each continuation after its own tag and parameter name, so
`@throws IllegalArgumentException` indents further than `@param`.
The `### Prose Paragraphs` "Good" example was also not a formatter
fixed point. Both now show verified output.

### Javadoc paragraphs of any length distribute, and inline tags stay whole

Two related limitations, both carried on the 0.8 backlog and both
resolved here.

**Distribution at three or more lines.** A new minimum-raggedness
pass replaces the soft-target rebuild for javadoc. It charges the
slack of EVERY line, the last one included — classic minimum
raggedness leaves the last line free, which packs the early lines
and produces exactly the orphan being removed. Correct at any line
count. Given this source:

```java
    /**
     * Returns the total number of milliseconds that elapsed from the moment this batch was first created until the point at which it was finally closed.
     */
```

0.7.0 emitted a stranded last line; this release distributes the
same three lines evenly:

```java
    // 0.7.0
     * Returns the total number of milliseconds that elapsed from the moment
     * this batch was first created until the point at which it was finally
     * closed.
    // now
     * Returns the total number of milliseconds that
     * elapsed from the moment this batch was first created
     * until the point at which it was finally closed.
```

**Inline-tag atomicity.** Reflow splits on whitespace, so
`{@link Foo#bar(int, Map)}` arrived as several words and greedy
fill broke between them. An inline tag is one semantic unit and is
now one token:

```java
    // 0.7.0
     * The identifier of the {@link
     * SampleRequestHandler} that accepted this particular request.
    // now
     * The identifier of the {@link SampleRequestHandler}
     * that accepted this particular request.
```

A tag wider than the line budget stays split — holding it whole
would overflow, which no later tier could repair.

**Only where the formatter already reflows.** Both improvements
ride on the existing `_javadoc_needs_reflow` gate, which fires on
an over-long line or an orphan continuation. A paragraph already
wrapped tidily by a previous greedy pass is NOT rewritten: feeding
the "0.7.0" block above back in leaves it alone, because all three
lines are inside 80 and the first word of each line would not have
fitted on the line before it. That is deliberate — it keeps the
release from churning every javadoc comment in an adopting code
base to buy a cosmetic gain — but it does mean the improvement
only reaches a paragraph when something else already required it
to be reflowed.
Code bases already formatted by 0.7.0 do pick up the tag fix
retroactively, because greedy's split-tag output leaves an orphan
continuation and so trips the gate on its own.

**0.7.0's layout is the floor.** The new pass is a candidate, not a
replacement: it is adopted only when it removes an orphan or a split
tag **without** introducing either, never costs a line, never
overflows, and survives the stability check below. So it can improve
on the previous layout but never regress it. An earlier attempt that
simply replaced the algorithm regressed 11 paragraphs, because its
fallback went to plain greedy rather than to the balanced result.

**The stability check, and what it still leaves undone.** A line
that starts with `{@` or `<` splits a paragraph, and a line the
prose-line predicate rejects — a leading `@` block tag, `<li>`, an
indent of its own — ends the run entirely. Moving any of those to
the head of a line changes how the NEXT pass groups the paragraph,
so the formatter's output becomes a function of its own previous
output: the failure family this release exists to remove. A
candidate is therefore replayed through one simulated following
pass and adopted only if it reproduces itself. Without the check,
seven corpus files stopped converging; with the check modeling
only `{@`/`<` and not the `@` block tag, ordinary prose containing
a word like `@Override` fails to converge on the second pass — see
`javadoc_reflow/25_block_tag_word_is_a_boundary`. That construct
does not occur in the trial corpus at all, which is why five rounds
of corpus measurement did not surface it, and why the guard is
pinned by a fixture and unit tests rather than by corpus figures.

The check does not apply to `@param` / `@return` / `@throws`
descriptions. That path selects itself on the tag keyword, cannot
flip to the prose-splitting path, and re-flattens its lines rather
than splitting them at a tag, so no boundary can materialize there;
applying the check anyway refused four good layouts for a boundary
that does not exist. Those four converge either way, so this is a
quality gain rather than a convergence fix.

Where the check does bite is a tag long enough that it can only sit
on a line of its own, with multi-line prose ahead of it. 10 corpus
paragraphs are refused for this reason and keep the greedy layout
with the tag still split — for example
`{@link TaskHandler#handleTask(String, Map, int, Scheduler)}` at 59
columns. Fixing those means retiring the paragraph splitter's
`{@`-at-line-start rule, which would reflow paragraphs authors
deliberately laid out tag-per-line; that is deferred, and is now
the only javadoc item on the backlog.

Corpus effect: 210 paragraphs improved (146 orphans removed, 56
split tags joined, 8 both), 164 of them at three or more lines,
across 68 files. By path, 146 go through the stability check (86
orphan-only, 52 split-only, 8 both) and 64 take the tag-description
path (60 orphan-only, 4 split-only) — the two 146s are a
coincidence, not the same set.

No paragraph regressed on the four guarded axes — line count, line
width, orphan introduction and split-tag introduction — verified
across all 210 adoptions and, per file, across all 504. 39 of the
210 are measurably more ragged than before, and all 39 are
split-tag-only fixes, so the raggedness is purely the price of
letting tag atomicity outrank evenness; no orphan-fixing adoption
is more ragged than what it replaced. Lines over 80, total line
count, advisory count and convergence are all unchanged.

### Line comments the author split are left alone

Considered and deliberately not done. A run of `//` lines gives no
reliable signal for whether it is one wrapped comment or several
adjacent ones, and merging the wrong pair silently damages source.
Of 23 candidate sites in the trial corpus — a trailing line of
three words or fewer that would have fit on the line above — four
were commented-out code (`// else {` … `//}`), one a tabular column
legend, and three pairs of independent statements (`// we must have
an acquired connection` followed by `// create a handler`). Only a
majority, not all, were genuinely one sentence, and no syntactic
test separates them; it takes reading the English.

What the formatter can own it already does: a single comment too
long for one line is wrapped and balanced by the formatter itself,
where it knows the text is one unit.

### Record headers wrap

Record declarations had no header cascade: the components and any
`implements` clause were written straight out. A record whose header
overflowed simply stayed overflowed — six in `SzRecord.java` ran to 94
columns — and because `_emit_formal_parameters` source-preserves a
component list that spanned rows in the original, an author's packed
layout was re-indented rather than re-flowed and reached 88 columns.

The spec's "Record Headers" priorities are now implemented as written.
Priority 2 moves `implements` to its own single-indented line and
leaves the components alone; the components only break if they still
do not fit once it has moved:

```java
    public record SzFullAddress(String fullAddress, String addressType)
        implements SzAddress
```

Priority 3 paren-aligns one component per line, priority 4 drops them
to a double-indented block, and both keep `implements` on its own
line. The component list runs the same cascade as method parameters,
from the same code, so `force_wrap` also retires source preservation
here — which is what lets a pre-wrapped list be re-flowed instead of
replayed.

One shape needed an explicit rejection. A component list that wraps
itself puts the closing `)` on a continuation row, and an `implements`
clause written after it trails that row — a shape none of the
priorities produce. Width alone does not catch it, because once the
components have broken every row can sit under the limit; the check
would pass and commit. It is rejected the same way the argument-list
cascade rejects an argument that wrapped.

### Annotation arguments wrap (spec A3)

`_emit_annotation_argument_list` emitted a single line and nothing
else. The priority cascade the standards document describes for
annotations — "Annotation arguments wrap per the method-call
argument rule … Treat `@Annotation(...)` as a call site for
wrapping purposes" — had never been written, in any release.

An annotation that did not fit simply ran past 80 characters, and
did so SILENTLY: advisories fire from a cascade's terminal commit,
and with no cascade there was no commit to fire from. The trial
corpus carries five such lines across three files, every one a real
checkstyle `LineLength` failure that the formatter neither fixed
nor reported. `LineLength`'s `ignorePattern` does not cover them
and the suppressions file does not list the check.

```java
    @DisabledIf(value = "checkBootstrapBuild", disabledReason = "This test only runs against a bootstrap build")

    @DisabledIf(
        value = "checkBootstrapBuild",
        disabledReason = "This test only runs against a bootstrap build")
```

The first line is 112 characters as 0.6.0 emits it;
the three below it are 16, 38 and 73. Both are real: the shape is
`InstallUtilitiesTest.java` in the trial corpus.

The annotation argument list now delegates to the call cascade, as
the spec says to. **One case does not delegate**: a sole argument
whose value is an array, either as the argument itself
(`@CsvSource({ … })`) or as the value half of a pair
(`@ValueSource(strings = { … })`).

Breaking after `(` is worth a line only if what follows then fits
on one row. When the array must span rows anyway, the break
strands its `{` on a row of its own and pushes every element four
columns further right — measured on the corpus shape, a 112-column
line becomes 116. So the array keeps the list inline and owns its
rows. Delegating unconditionally was tried first and rejected on
that evidence: it changes 8 files instead of 5, adds 15 lines
instead of 4, and introduces an over-80 line while removing five.

This is the method-call rule "if an argument breaks, the list
breaks" read in reverse. There, breaking separates arguments that
would otherwise run together; here the array is the only argument,
so breaking around it separates nothing and costs a line.

**5 of the 504 corpus files change.** All five over-long
annotation lines are resolved, taking lines over 80 from **1562 to
1557**; total lines rise by 4; advisories (289) and convergence
(one second pass, none third) are unchanged; the named-node
sequence of every file is identical before and after.

### A grammar-shape sweep for constructs the corpus lacks

Two defects in this release were in shapes no corpus file
contains -- a C-style array dimension on a parameter, and a
receiver parameter broken across rows. The AST round-trip gate
could not have found either: it compares the formatter against
itself on corpus files, so it only sees shapes the corpus has.

A new sweep covers 29 constructs the corpus does not exercise --
static and instance initializers, labeled break, `do`/`while`,
intersection casts, sealed/`permits`, `instanceof` patterns,
compact record constructors, `switch` arrow with `yield`,
explicit type arguments, `assert`, method references, C-style
dimensions on fields and constructor parameters, and others.

The invariant is deliberately weak so it survives new support:
for each shape the formatter either formats it -- output parses,
converges, and keeps the same named-node signature -- or declines
it with `NotImplementedError`, which the CLI reports as REFUSED,
exits 0 on, and leaves the file byte-identical. What it may never
do is raise anything else, emit output that does not parse, lose
a node, or fail to converge. A shape that gains support moves
between the two branches with no edit to the test.

The signature check is the part that earns its keep. Parsing and
converging are too weak on their own: dropping `[]` from
`int x[]` gives `int x`, which parses and converges perfectly
while declaring a different type. Confirmed by neutering the
dimensions fix and watching the sweep go red.

Five shapes currently take the refusal branch -- intersection
casts, sealed/`permits`, `instanceof` pattern binding, explicit
type arguments on a call, and `assert` -- all pre-existing,
documented refusals rather than new limitations. No shape
corrupts, crashes or fails to converge.

### C-style array dimensions were dropped from signatures

Java allows the brackets on either side of the name. `int[] a`
puts them in the type; `int a[]` puts them in a `dimensions`
child of the declaration. Both declare `a` as `int[]`.

The second form was emitted without the brackets, on both the
inline and the column-aligned parameter paths, and on a C-style
return dimension (`int m()[]`). That is not a layout change --
it rewrites the signature:

```java
    static int sum(int values[], String label)   // before
    static int sum(int values, String label)     // after
    public static void main(String args[])       // before
    public static void main(String args)         // after
```

Verified with the JDK 21 compiler: the formatted file stops compiling,
with "for-each not applicable to expression type" and
"incompatible types: int[] cannot be converted to int". The
`main` case silently stops being `main`.

This is PRE-EXISTING -- 0.6.0 emits exactly the same loss -- and
is fixed here rather than deferred because the failure is silent
and the output does not compile.

**No corpus file changes.** Zero of the 533 files across the five
repositories use the C-style form, which is also why the AST
round-trip gate never caught it: the shape is not in the corpus.
Local variables and fields were already correct; only parameters
and return dimensions were affected.

### A receiver parameter broken across rows crashed the formatter

`Emitter.write` rejects newlines, and a receiver parameter
(`void m(A this)`) was written with its source text unchanged.
An author who broke the line between the type and `this` produced
a `ValueError`, which `format_file.py` reports as PARSE ERROR and
exits 1 on -- a crash on valid Java, and an exit code that stops
an adopter's build or format-on-save hook.

The rows are now joined into one, EXCEPT when the parameter
carries a `//` comment. Stripping each row's own indentation
cannot corrupt a literal, because a Java string literal cannot
contain a raw newline, so nothing collapsed is ever inside one —
but a `//` comment is terminated by its newline and nothing else,
so joining `A // why` with `this` yields `A // why this,`, which
comments out both the parameter and the comma and does not parse.
Those rows are preserved instead, which keeps the newline that
terminates the comment. A `/* */` comment has an explicit
terminator and still joins.

Unlike the dimensions defect above this one is NEW in 0.7.0, and
it replaced something worse: 0.6.0 did not crash because it
DELETED the receiver parameter from the signature entirely, which
discards any annotation attached to it. Receiver parameters
became emittable in this release; this completes that work.

### A comment among array elements is placed, not inlined

Retiring the array-creation source-preserve path (below) took a
protection with it. tree-sitter makes a comment a NAMED child, so it
arrives as an element and gets a separator written on each side:

```java
    String[] a = new String[] { /* a */, "x", "y" };
```

a stray comma, and the Java compiler rejects it. A `//` comment is
worse — it runs to end of line and swallows every element after it
along with the closing brace:

```java
    String[] a = new String[] { "alpha", // first one, "bravo", "charlie" };
```

A three-element array becomes one, and the file no longer compiles.
Both were confirmed with the compiler in each direction: the source
compiles and the formatted output does not.

The multi-row case is a regression in this release — 0.6.0 replayed
such an array verbatim and got it right. The single-row case is
older and corrupts in 0.6.0 too.

A comment among array elements is now PLACED. The array goes one
element per line and each comment is kept where it was written:

```java
    String[] names = {
        "a",  // first
        "b",  // second
        "c"  // third
    };
```

Side comments are not column-aligned — each gets exactly two
spaces after the code, per the "End-of-line side comments" rule.
The last element has no comma, so its comment sits one column
left of its neighbors'.

One per line is forced rather than preferred — a `//` comment runs
to end of line, so an element or a closing brace sharing its line
would be swallowed, which is the original defect.

Which element a comment belongs to is read from the source rows,
because two shapes that look identical in the node list mean
opposite things. `{ "a", // first` is a side comment ON `"a"`;
`{ 1, /* two */ 2 }` is a leading comment FOR `2`. A comment is the
previous element's side comment when that element ends on the
comment's row and the next element starts lower down; it is the
next element's leading comment when that element starts on the
comment's own row; otherwise it had a row to itself and keeps one.

This release first REFUSED the construct instead, which left a
whole file unformatted for one commented array and told the
developer nothing useful. That was the wrong trade and is reverted
here; the catch header still refuses, because its comment positions
are genuinely ambiguous in a way an array's are not.

Verified with the compiler rather than by inspection: each shape
above, and the source it came from, were compiled on JDK 21 and
run, and printed the same array. No array initializer holds a
comment anywhere in the five adopting repositories — 533 files —
so nothing in the trial changes.

### Escalation exemptions, and array initializers stop preserving

Extending the argument-breaks rule to priority 3 exposed two ways the
escalation could fire on rows the argument list did not put there.

**Both priority 3 escape signals now share the same exemptions.** A row
left of the continuation column is evidence of an escape only when this
argument list's cascade chose that anchor. A text block's content starts
where the author wrote it — often column 0 — and an argument replaying
source rows carries its own columns; neither says anything about this
list. `p3_arg_escaped` was testing every row regardless, which pushed 8
corpus lines over 80.

**The array-creation source-preserve path is retired.** It replayed a
multi-row `new Type[] { ... }` verbatim with no re-anchoring, so when the
escalation moved the argument's first row to `block + 4` the preserved
continuation stayed where the author left it — the two halves of one
argument ending 24 columns apart, as a stable fixed point:

```java
        reporter.reportEverything(
            alphaArgumentValueNumberOne,
            new String[] { "aa",
                                    "bb" },          // stranded
```

Suppressing the escalation for preserved arguments was tried first and
rejected: it made the choice of shape depend on whether the array
happened to be written across rows, which is the history-dependence this
release exists to remove, and it left one file oscillating. Retiring the
path instead makes array layout a function of the AST like everything
else. Two files change; one of them is the stranding defect above, and
the other loses an author's hand-grouping of `--flag, value` pairs, which
is what `// CSOFF` is for.

Four preserve channels reachable from argument emission remain — switch
rules, formal parameters, and the argument-list comment and CSOFF cases.
The escalation is suppressed for arguments that use them, which is
correct for the comment and CSOFF cases (those are content, not layout)
and a stopgap for the other two.

### The argument-breaks rule now holds at priority 3

"If an argument breaks, the argument list breaks" was enforced at
priorities 1 and 2 but not priority 3. Under priority 3 each argument
already has its own line, so the gap looked harmless — but an argument
that wraps there puts its own continuation at exactly the column its
siblings occupy, and the continuation stops being distinguishable from
an argument:

```java
        multilineFormat(rr.getFormat()
                        + " record not as expected:",
                        "RECORDS TEXT: ",
```

Falling through to priority 4 gives the arguments their own column:

```java
        multilineFormat(
            rr.getFormat() + " record not as expected:",
            "RECORDS TEXT: ",
```

Arguments that inherently own rows stay exempt, as everywhere else the
rule applies. The round-2 correction to the escape scan is what made
priority 3 reachable for a wrapping first argument, which is why this
gap surfaced now rather than earlier.

The change usually costs a line: of the 126 files that take a different
shape, 94 grow, 15 shrink and 17 stay the same length. What it buys is
that an argument comes back whole where it used to be split at the
paren-aligned column — a nested call, a chain, or a string
concatenation:

```java
    // before                            after
    engine.findPath(startRecordKey,      engine.findPath(
                    ...                      ...
                    SzRecordKeys.of(         SzRecordKeys.of(avoidances),
                        avoidances),         requiredSources);
                    requiredSources);
```

Cost: 126 files take a different shape and the corpus grows 606 lines
(+0.27%). Lines over 80 are unchanged, files needing a second pass are
unchanged at 6 _as of this change_ — later work takes that to 1; see
"Verification" for the release's final figures — and the count of
files reformatted against 0.6.0 moves
only 322 to 324 — 124 of those 126 files were already being reformatted,
so an adopter's diff grows by two files.

### Argument separators are now reserved for

`emit_p4_multi_arg` appends a `,` after every argument and a `)` after
the last, and reserved for neither. An argument that measured itself as
exactly 80 columns therefore committed, and the separator landed in
column 81 — invisible to the argument, which fit, and to the loop,
which had already committed. Latent until the priority 3 rule above
routed more lists through this path, where it produced 22 over-long
lines.

The reserve deliberately drops the **inherited** tail reserve for every
argument but the last. That inherited value stands for characters the
parent appends after the whole construct — an enclosing statement's
`;` — which land on the construct's final line only. Carrying it onto a
middle argument's row makes the budget one character too tight and
splits an argument that is legal at 80:

```java
                SzConfigManager.class.getMethod("registerConfig", String.class),
```

This is the fourth off-by-one of the same family in this release, after
the enhanced-`for` closing paren, the escape scan's row range, and the
parameter-alignment width test. All four shared a shape: a width
measured over a span that included something the construct did not
write, or excluded something it did.

### Double-indenting parameters only when it gains room

Priority 3 breaks after the opening parenthesis to escape a paren
column pushed far right by a long return type and method name. When
the parenthesis already sits at or left of the double-indent column,
that break moves every parameter FURTHER right and cannot help, so
priority 2 is now kept as the narrowest available shape:

```java
    // paren at column 11, double-indent would be 12
    void m(SomeExtremelyLongQualifiedTypeName a,
           int aParameterWithAnExtremelyLongName)

    // paren at column 19 — the break is genuinely narrower
    StringBuffer m(
            SomeExtremelyLongQualifiedTypeName a,
            int aParameterWithAnExtremelyLongName)
```

The test is the column of the `(`, not the length of the method name:
the return type, modifiers and type parameters all push it right. No
file in the trial corpus changes — the shape needs a very short
signature alongside unusually long parameters — but priority 3 is the
terminal candidate, so getting it wrong meant emitting the widest of
the available shapes with nothing downstream to correct it.

### Advisories where the formatter declines to reflow

Two silent exits now report themselves. A parameter list that cannot
fit even with every parameter on its own line at the deepest indent
had no advisory at all — the formatter wrote a 114-column line and
said nothing. And a javadoc line preserved as structural, which by
design is never reflowed, said nothing either. Both are spec C1
emit-and-warn sites; the warn half was missing. The failure mode was
a developer hitting a checkstyle `LineLength` failure, running the
formatter, seeing no change and no output, and concluding the
formatter was broken.

Both advisories respect checkstyle's own `LineLength` `ignorePattern`,
so a line the build will not reject does not generate noise. That
matters more than it sounds: without the exemption, `@see <a href=...>`
javadoc produced 123 advisories across the corpus, 73 of them in one
file and none of them actionable. With it, 17 advisories are added in
total and every one names a line that genuinely fails the build.

### Wrapped parameter lists align their names

`_emit_formal_parameters` never implemented the column alignment the
spec has always specified for wrapped parameter lists — names
left-aligned on the first 4-space tab stop past the longest type. Its
own docstring recorded the omission as pending. Every aligned
parameter list in the trial corpus was aligned because the _author_
aligned it and source preservation replayed the layout, so the corpus
was split almost evenly between aligned and single-spaced lists —
sometimes both inside one file, depending on which lists happened to
overflow.

Priorities 2 and 3 now generate the alignment:

```java
    public void find(String                  startKey,
                     String                  endKey,
                     int                     degrees,
                     java.util.Set<String>   avoidances,
                     java.util.Set<String>   requiredSources)
```

Two carve-outs, both because the measurement would not describe the
list. A single parameter is not padded — alignment forms a column and
one name has nothing to form it with, so the gutter would read as a
mistake. A list containing a varargs or receiver parameter is not
padded either: its prefix is not a bare type, so one measured width
does not model it.

Padding can push a priority 2 line past the limit, in which case the
cascade falls to priority 3 as it is defined to. That happened twice
in the fixture suite and the results land at 66 and 50 columns.

Priority 3 has no such escape — it is the terminal candidate — so
there the aligned and unaligned forms are compared and alignment is
given up when it is what costs the width. The shape that needs this
is a short type sharing a list with a long one, since the short
type's name is padded out to the long type's column while still
carrying its own full length:

```java
        void m(
                SomeExtremelyLongQualifiedTypeName  a,
                int                                 aParameterWithALongName)
                                                    // 82 aligned, 50 not
```

Measured across the corpus the alignment adds **8 lines** and
introduces **no** new over-80 line, touching 30 files.

### Argument-list escalation no longer misfires on the first argument

The whole-list escalation to priority 4 scanned one row too many. It
captured `Emitter.line_count` before an argument emitted and then
scanned from that index — but `line_count` excludes the in-progress
line, so the first row it examined was the row already open when the
argument began, which the argument did not create. For argument 0
that row is the call line itself, whose indent is the statement
indent and therefore always left of the continuation column. Every
call whose first argument wrapped reported an escape and skipped
priority 3 — the paren-aligned shape the escalation exists to
preserve:

```java
        someMethod(innerCall(alphaArgumentValue,
                             betaArgumentValue,
                             gammaArgumentValue),
                   second);
```

That fits in 49 columns; the release had been pushing it to the
priority 4 block-indented shape at a cost of one line. The scan now
starts one row later. For arguments after the first the skipped row is
the argument's own first row, which the argument list opened at
exactly the continuation column and so could never be an escape —
making the change a no-op there. The deep-orphan case the escalation
was written for still escalates.

### Enhanced-`for` reserves room for its closing parenthesis

The wrapped enhanced-`for` path emitted the iterable with no budget
for the `)` that follows it, because the inline attempt's reserve was
discarded along with everything else when the emitter rolled back. A
header whose iterable ended near the limit therefore closed in column
81 — silently, with no advisory, and the result is idempotent, so no number of
reformats would repair it. The path now reserves one character,
matching every sibling construct (basic `for` and `if` reserve two for
`) {`; this needs one because the Allman brace moves to the next
line). The related inline fit test also now accounts for any reserve
inherited from an enclosing construct, which it had ignored while the
value emission budgeted for it — reachable inside lambda blocks,
anonymous-class bodies and `throw` arguments, where it let an
identical header wrap or not purely by context.

### Source preservation

Four changes. Three narrow when the formatter defers to the
author's layout; the fourth stops the remaining deferral from
being silent.

**The width-based fallback is retired.** Preservation now fires only
for its two correctness reasons — interleaved `//` or `/* */`
comments, and `// CSOFF` regions. The third trigger, "the source
spans rows and its first line fits at the emission column", is gone.

That trigger was a fallback meaning "the formatter cannot obviously
do better, so keep what is there" — and on any file the formatter
has already touched, what is there is whatever an EARLIER VERSION
wrote. It was therefore a propagation channel for the formatter's own
past mistakes: the orphaned continuation at
`SzCoreEngineReadTest.java:110-111` survived every pass because the
orphan is in the source and the gate faithfully re-emitted it. It
also made layout history-dependent — two semantically identical files
formatted differently according to how they happened to be typed.

Every remaining multi-row argument list now goes to the wrap engine,
so output is a function of the AST alone. Files written by older
releases are re-flowed by the next ordinary format pass; there is no
special mode to run and no adopter action required.

Removing the fallback left every remaining branch in
`_arg_list_takes_source_preserve_path` returning the same `False` as
the function's own fallthrough — around 155 lines that read as live
policy while being unobservable, one of them doing a full AST walk
2,113 times across 250 files to compute an answer nobody could see.
Those branches are deleted, along with the helpers that existed only
to serve them: `_arg_list_single_line_estimate` and its
`_estimate_normalize` helper, `_arg_list_has_semantic_multi_row_arg`,
the `_SEMANTIC_WRAP_ARG_TYPES` set, and the never-wired
`_rhs_is_multi_segment_chain`. The predicate is now what it claims to
be — multi-row plus either interleaved comments or a CSOFF region.
Output is byte-identical across all 504 trial files, which is what
makes this safe to do inside the release rather than after it. What
those rules were for, and the subtleties worth keeping (the
string-literal-safe width estimator, and a geometric alternative that
was measured and rejected), are recorded in the new
`building/source-preservation-history` FAQ so the reasoning survives
the code.

**Preserved continuation columns are re-anchored — then the path
that needed it was removed.** Mid-release, preservation replayed the
author's columns literally, so re-indenting the enclosing statement
left the continuation aligned with nothing; every preserved row was
made to shift by the construct's own displacement, floored at the
canonical continuation column.

That shift no longer runs. The width-triggered preservation it
served is gone (see "a dead preservation path" below), and the two
cases that survive — interleaved comments, and `CSOFF` regions —
emit verbatim on purpose, because their columns carry meaning. So
the shipped behavior is: preserved rows keep the author's columns
and do not follow a re-indented statement. The standards document
said the opposite until this was checked against the formatter.

**Preservation yields to the nested-call rules.** It no longer fires
for the shapes those rules own outright, nor when the source shows an
ordinary argument that wrapped — the "if an argument breaks, the
argument list breaks" rule lives in the wrap engine, and
preservation was consulted first and short-circuited it. This also
stops a preserved argument list from suppressing the method-chain
cascade's Q-CHAIN-4 backoff. Constructs that legitimately span rows
(block-bodied lambdas, text blocks, anonymous classes) stay on the
preservation path, which is what keeps
`execute(new Runnable() { … })` and `performTest(() -> { … })`
idiomatic.

**A preserved row that is over 80 columns now warns.** The verbatim
path returns before every other advisory site in the cascade, so a
comment-bearing argument list that replayed wider than the limit
produced no warning at all — checkstyle rejected the line and the
formatter that emitted it said nothing. That gap arrived with the
narrowing above: before it, this shape did not take the verbatim
path (0.6.0 emitted `f(/* c */, a)`, with a spurious comma, which
does not parse). Preserving the rows is the fix; the advisory is
what keeps the fix from trading a loud defect for a quiet one. The
remedy text points at the source layout rather than at an operand
split, because no break point on this path was the formatter's to
choose.

It does NOT fire inside a `// CSOFF` region. This path is taken for
two different reasons — interleaved comments, and a CSOFF region —
and only the first wants an advisory. A CSOFF region is the
developer having already told checkstyle to ignore those lines, so
no build failure is coming and a warning there is pure noise. The
per-line exemption filter cannot catch this: it models the
`ignorePattern`, while CSOFF is a separate
`SuppressWithPlainTextCommentFilter` mechanism that needs the file,
not the line.

That distinction came out of the consumer trial, which is the only
place it could have. The first version of this advisory fired on 14
sites corpus-wide and **every one of them was inside a CSOFF
region** — it warned exclusively where checkstyle would not
complain. Corpus advisories are therefore unchanged at 289, and
output is unchanged on all 504 trial files. The gap it closes is
real but unrepresented in the corpus: a comment-bearing list that
overflows OUTSIDE a CSOFF region, pinned by unit test rather than
by a corpus file.

### Method chains: the back-off test no longer reads source rows

The chain cascade decides whether to back off to one segment per
line by predicting whether a segment's argument list will emit
multi-line for a _legitimate_ reason (which does not strand the
tail) or because the wrap engine had to break to fit (which does).
That prediction asked whether an argument of type
`lambda_expression`, `binary_expression` or `method_invocation`
spanned rows **in the source**.

Retiring the width-based preservation fallback invalidated the
question. Before, a multi-row `method_invocation` argument was
likely to be re-emitted multi-row, so its source shape was a fair
predictor. Now every such argument goes to the wrap engine, which
will pull it back onto one line — so "it spans rows in the source"
predicts nothing beyond how the file was last written. It was the
last channel by which stale layout steered a live decision, and it
alternated forever between two shapes:

```java
            // pass 1 — inner call on one source row, so the
            // segment is "wrap-engine multi-line": chain backs off
            boolean usePostgres = Boolean.TRUE.toString().equals(
                System.getProperty("com.senzing.listener.test.postgresql"));

            // pass 2 — that output has the inner call spanning rows,
            // now read as "legitimate": no back-off, and the chain
            // takes one segment per line instead
            boolean usePostgres = Boolean.TRUE
                .toString()
                .equals(
                    System.getProperty("com.senzing.listener.test.postgresql"));
```

The example is at four levels of indentation because that is what it
takes: at method-body depth `.equals(...)` closes on column 80 and
the argument stays inline, so nothing alternates. The oscillation
needs the argument to overflow at the paren-aligned column while
still fitting one indent level in.

The test now asks the structural question — does the argument _own_
its rows (block-bodied lambda, text block, anonymous class)? —
using the same `_arg_owns_its_rows` predicate as the
"if an argument breaks, the argument list breaks" rule, and for the
same reason. Structurally-owned rows are the only rows the wrap
engine cannot reclaim, so they are the only ones that legitimately
strand a chain tail.

One construct in the corpus still takes a second pass to settle — a
chain-with-lambda re-shape. What this release eliminates is the
harder case: output that never settles at all.

### Argument lists: all-on-one-continuation-line tier (priority 2b)

New priority 2b. When the arguments will not fit priority 2's
two-line packed shape but **all** of them fit together on one
continuation line, break immediately after the `(` and place them
there at single indentation:

```java
        BadOptionParametersException ex = new BadOptionParametersException(
            COMMAND_LINE, CONFIG, "--config", List.of());
```

This is the zero-arguments-on-the-call-line member of the same greedy
family as priority 2, whose rule is two lines maximum: zero or more
arguments on the call line, all remaining arguments on ONE
continuation line, otherwise one per line paren-aligned. It is
numbered 2b, and tried immediately after priority 2, because that is
where it runs — an earlier draft of this release called it "3b" and
documented it as running after priority 3, which never matched the
implementation. Skipped for embedded calls, like priority 2 — it is a
greedy tier and the nested-call rules withdraw the greedy family from
those positions.

Without this tier the cascade jumped from paren-aligned straight to
one-argument-per-line, which cost three lines per site on a very
common shape.

### Enhanced-`for` header wrapping

Enhanced-`for` headers now wrap. The primary break is **before the
`:`**, with the colon leading the continuation line so the iterable
stays attached to it, and the opening brace goes Allman because the
header is multi-line — the same exception that already governs `if`,
`while` and `switch`:

```java
            for (Map.Entry<String, Map<String, SzFlagMetaData>> entry
                    : parent.entrySet())
            {
```

The header was previously written straight out with no cascade, so 25
sites across the four trial source bases simply overflowed (up to 103
characters). Basic `for` already wrapped; this was a missing node type
rather than a policy gap.

### `switch` brace placement

`switch (value)` now keeps its opening brace on the same line, as
the "Switch Statements and Expressions" section of the standards
requires. The emitter had been writing an unconditional newline,
so every `switch` got an Allman brace — 98 sites across the four
consumer source bases, and the correct same-line form was never
produced at all. Checkstyle does not gate brace placement on
`LITERAL_SWITCH`, which is why this went unnoticed.

The "Multi-line Conditions" exception still applies: when the
condition's rendered output spans more than one line, the brace
drops to its own line so the condition stays visually separate
from the body. This now mirrors `_emit_if_statement` exactly,
including the two-character tail reserve for the `) {` that
follows the condition.

### Multi-catch clauses

`catch (A | B | C e)` union types now wrap: inline when they
fit, otherwise paren-aligned one exception type per line, with
a `multi-catch` overflow advisory. 0.6.0 had no wrap logic
here and emitted a silent 125-character line.

### Dependencies

`tree-sitter` 0.25.2 → 0.26.0. Only the Python binding moves;
`tree-sitter-java` stays at 0.23.5, so the grammar node-name
set the emitter dispatches on is unchanged. Formatter output
is byte-identical to 0.25.2 across all four trial source bases
and the advisory logs match exactly.

Note for future bumps: `requirements.txt` pins are mirrored by
`GRAMMAR_VERSION` in `format_java.py`, and
`TestGrammarVersionPins` fails the build when the two drift.
Dependabot can only edit `requirements.txt`, so its bump PRs
always arrive red and need `GRAMMAR_VERSION` bumped in the
same commit. `requirements.txt` now says so in a comment.

### Build and CI

- Removed the redundant `/tooling/scripts/tests` pip ecosystem
  from `dependabot.yml`. `tests/requirements.txt` pulls the
  runtime pins in via `-r ../requirements.txt`, so both
  entries covered the same dependency set and every bump
  arrived as two identical PRs (#23/#24, #38/#39, #43/#44,
  #46/#47), resolved each time by closing one by hand.
- New `corpus-gate` job in the pytest workflow. The fuzz
  (AST round-trip, idempotency) and performance gates resolve
  their corpus to `<consumer>/src`, which does not exist in a
  standalone checkout — so they had been skipping on every CI
  run, leaving those properties unchecked. The job checks out
  `senzing-garage/senzing-commons-java` at a pinned release
  tag and points `SENZING_JAVA_FUZZ_CORPUS` at it. Pinned
  rather than tracking `main` so an unrelated consumer commit
  cannot turn this repo's CI red.

### Verification

- 1000/1000 pytest on the pinned tree-sitter 0.26.0. That figure needs a
  consumer checkout: `test_fuzz_corpus.py` skip-marks when no corpus is
  found, so a standalone clone collects 790 and the 210 missing
  parametrizations are exactly the AST-equivalence and idempotency
  checks — the properties this release most needs verified. The new
  `corpus-gate` CI job exists to supply that corpus. New fixtures
  cover the nested-call wrap's two reachable shapes, a nested
  argument with no chain, a multi-argument enclosing call, the
  all-inline case, and three idempotency regressions: the
  `Boolean.FALSE.equals(result.get(x).getProcessedValue())`
  column oscillation, the chain back-off test reading source rows,
  and a first argument that wraps while the paren-aligned shape
  still fits. Two more lock the lambda-body boundary: an
  expression-bodied lambda whose inner call drops the greedy
  tiers, and a block-bodied one that keeps them. Five more cover
  the javadoc reflow: a three-line paragraph that distributes, an
  inline tag held whole, a candidate refused by the stability
  check, a block-tag word (`@Override`) inside prose, and a
  `@param` description that distributes. 41 new unit tests cover
  the reflow helpers directly. Eleven more fixtures lock the
  single-argument escalation and its exemptions: a wrapping
  expression-bodied lambda, a wrapping ternary, a text block kept
  on the call line, a parenthesized block-bodied lambda that must
  not escalate, a text block whose trailing arguments each take
  their own line, a text block whose content sits left of its
  closing delimiter and must keep its shape, and a three-declarator
  statement that has to reserve room for every name still to come,
  not just the next one, a chain whose receiver must not be left
  dangling, and a chain that ladders from either column and so
  keeps the inline shape, and an assignment that must match its
  declaration twin, and a parameter list whose longest type is
  exactly a multiple of four, pinning that the name column lands
  strictly past the grid rather than on it. 37 new unit tests
  cover `_is_text_block`, `_unwrap_parens`, the escalation
  invariant and the text-block re-indent — including a test
  pinning the grammar fact that there is no `text_block` node
  type, so a future tree-sitter that adds one fails loudly
  rather than silently re-deadening the check, and a
  five-shape check that re-indenting never changes a text
  block's value, each run with and without an interior blank
  line, so ten collected. Each of the three
  convergence guards, every new behavioral unit test and all
  but one of the release's 67 new fixtures were verified by
  reverting the corresponding fix and confirming the suite goes
  red. (An earlier draft of this paragraph said "ten of the
  eleven new fixtures", a count from early in the release that
  the fixture set long outgrew.) The
  exception is stated rather than glossed: the parenthesized
  block-lambda fixture is a shape lock, not a discriminator —
  the carve-out it is named for only bites when a body line
  cannot be brought under 80 at all, and the only inputs that
  do that render at a continuation column odd enough that
  freezing it in a golden file would enshrine a defect. That
  behavior is pinned by its unit test, which does go red on
  revert. Two drafts were caught this way and rewritten: the
  escalation assertion passed against the reverted formatter
  until it was tightened, and that fixture was twice rebuilt
  before being kept for what it actually locks.
  Deleting the single-line width estimator removed the 18 unit
  tests that covered it, so the count is not comparable with
  0.6.0's on a like-for-like basis.
- Trial-formatted `senzing-commons-java`, `sz-sdk-java`,
  `sz-sdk-java-grpc` and `data-mart-replicator` — 504 files,
  comparing the output of 0.6.0 against the output of this
  release on identical inputs. The corpus is every `*.java`
  under each repository's `src/`, taken at `146bac7` (106
  files), `d0466b1` (116), `d3ba6e8` (32) and `eafaf55` (250)
  respectively; `git archive HEAD src` from each reproduces it.
  Recorded because every figure below is measured against that
  set and none of them can be checked without it.
- A fifth repository adopts these standards, `sz-sdk-java-auto`,
  and is NOT part of that 504. It carries 29 Java files of its
  own at `ee2b3d0`; the other 636 under it belong to its
  `sz-sdk-java` submodule, which the corpus already covers. Every
  figure below says 504 and means these four repositories. The
  fifth was formatted separately and independently: 29 files, no
  refusals, no parse errors, 85 lines over 80 and 57 advisories,
  and it contains no commented array initializer either, so the
  "nothing in the trial changes" claims hold across all 533
  files. It is called out because reading "the corpus" as "every
  repository we apply this to" would be wrong by one repository.
- **No semantic change.** Comparing named-node sequences with
  comments excluded, 500 of the 504 files are structurally
  identical between the two releases. All four exceptions are
  the same thing: a braced, else-less `return` consequence
  collapsing to the Tier 1 `if (cond) return …;` form (two of
  the seven return a value rather than bare). Every file's `if` count
  is unchanged and only its `block` count falls —
  `SummaryStatsReportsTest.java` by two (71 `if`s throughout,
  block consequences 54 to 52 and bare `return` 8 to 10),
  `AbstractListenerService.java` by three, and
  `SzCrossSourceMatchCounts.java` and
  `SzCrossSourceRelationCounts.java` by one each. Freed columns
  brought each collapsed statement inside the limit for the
  first time; the collapse itself is existing documented policy,
  not new here. Every one of the seven sites is an else-less
  `return`, so there is no dangling-`else` hazard, and no file
  in the corpus gains a parse error. An earlier draft of this
  entry claimed one exception rather than four, having
  generalized from the single file that was inspected by hand.
- Corpus idempotency, measured the same way for both releases
  (format pristine source once, format again, compare): **26
  files needed a second pass under 0.6.0, 1 under this release**.
  Five of the six that remained mid-release were fixed by the
  convergence work above — the Tier 1 braced-`if` collapse and
  basic-`for` header wrapping, both of which were reading source
  layout. The one that remains is the chain-with-lambda re-shape in
  `AbstractSchedulingService.java`, which settles on its second
  pass. **Nothing in the corpus fails to converge**; the one file
  that used to take four passes was the javadoc case fixed above.

  Note for anyone re-measuring: taking the 0.6.0 _output_ as the
  starting point instead of pristine source reports fewer, because
  the first pass of the new release absorbs the second-pass changes
  that file needed anyway. The pristine baseline is the honest
  one.

- Lines over 80 characters across the four trees moved from
  1618 to 1557, and all 25 over-long enhanced-`for` headers are
  now wrapped. The 1,557 that remain are overwhelmingly content
  a formatter must not reflow. Measured against this release's
  output, in disjoint categories: 689 carry a javadoc
  `{@snippet}` / `@highlight` / `@replace` directive whose region
  markup breaks if it is wrapped, 338 are javadoc or line-comment
  prose, and 432 carry a string literal — commonly one already
  longer than the limit on its own. 588 of the 1,557 sit in a
  single file, `SzEngineDemo.java`. Only 98 are code carrying no
  string literal, and 26 of those are `import` statements, which
  the checkstyle `LineLength` pattern exempts in any case. The
  remaining residue is unwrappable in an AST-preserving
  formatter; the record headers and the over-long annotations
  that used to be in this list are fixed above.
- Deep orphaned continuations — a construct's contents emitted
  left of the `(` they belong to — fell from 37 to 3.
- 362 of 504 trial files are reformatted, a net **+1,626 lines**
  (about +0.7% against 220k). Both figures are measured against
  **0.6.0's output**, not against pristine source — they are what
  an adopter already on 0.6.0 sees when they bump the pin. Starting
  from unformatted source instead, 416 of 504 files change and the
  delta is +8,242 lines. The release trades lines for
  compliance and predictability: rule 1 breaks each nesting
  level of an embedded call onto its own row, and "if an
  argument breaks, the argument list breaks" turns a packed
  partial break into one argument per line. The new
  all-on-one-continuation-line tier and the retired preservation
  fallback pull in the other direction but do not cover the
  cost. Growth is concentrated in argument-dense test files —
  the largest single increase is 163 lines in a 3,000-line
  parameterized test.
- Eighteen existing fixture golden files updated, each reviewed and
  confirmed an improvement — `arg_list_wrap/05`, `06`, `07`
  and `11`, `method_chain_wrap/11`, `14` and `16`,
  `line_comment_reflow/07`, `text_block/03`, and
  `explicit_constructor_invocation/01`; plus eight more that
  locked wrapped parameter lists without name alignment —
  `arg_list_wrap/12`, `binary_wrap/03`, `condition_wrap/04` and
  `08`, `method_chain_wrap/10`, `method_decl_wrap/02` and `04`,
  and `ternary_wrap/08`. The most
  illustrative is `method_chain_wrap/11`, which had been
  echoing an author layout whose continuation sat at column
  12 while the call it continued opened at column 20.
  `method_chain_wrap/18_p1f_factory_deep_dot` is renamed to
  `18_factory_chain_breaks_at_first_dot`, since it no longer
  locks the removed tier.
- Javadoc `<pre>` handling re-verified rather than changed: no
  `<pre>` line is added or removed anywhere in the four trial
  diffs, and a direct test of a `<pre>` ASCII box diagram with
  long wrappable prose on both sides preserves the diagram
  byte-for-byte. The 0.6.0 pre-release report of a destroyed
  diagram is resolved.

## [0.6.0] - 2026-07-14

Formatting release. Applies stricter line-length compliance
across method-call arg lists, method chains, assignment
statements, SQL DDL string concatenation, class headers,
lambda bodies inside method chains, javadoc `<pre>` blocks,
and array initializers; introduces a first-class overflow
advisory at every wrap site so adopters see actionable
warnings for shapes the formatter cannot split without a
source-level change.

### Array initializers

Array literals `{ … }` now wrap through a four-priority cascade
(see the "Array initializers" section of the standards for
detail):

- **Priority 1** — everything on one line: `String[] x = { "a", "b", "c" };`.
- **Priority 2** — break BEFORE the `=` when the RHS is a bare
  array literal and the whole array fits on one continuation
  line at block+4:

  ```
  String[] labelsWithLongName
      = { "firstItem", "secondItem", "thirdItem", "fourthItem" };
  ```

  Skipped for `new Type[] { … }` RHS (the `= new Type[] {`
  prefix consumes too much continuation-line budget for
  elements to fit).
- **Priority 3** — `= {` at end of the assignment line,
  elements greedy-packed onto continuation lines at block+4,
  closing `};` on its own line at the LHS indent. Middle
  continuation lines must carry at least two elements; the
  final continuation line may carry one:

  ```
  String[] many = {
      "firstItem", "secondItem", "thirdItem", "fourthItem", "fifthItem",
      "sixthItem", "seventhItem"
  };
  ```
- **Priority 4** — one element per line. Fires when Priority 3
  would place a single element on a middle line, or when any
  individual element is too long to share its line.

Unassigned array-literal contexts (return values, arguments,
annotation values) skip Priority 2 for the same reason as
`new Type[]` and cascade Priority 1 → Priority 3 → Priority 4.

Multi-dimensional arrays follow the same rules with one
exception: the OUTER initializer skips Priority 3 (greedy pack
of sub-arrays would compress rows onto shared lines and hurt
readability) and jumps directly to one-sub-array-per-line.
Each sub-array then recursively runs its own cascade
(Priority 1 → Priority 3 → Priority 4).

Pre-0.6 the array-initializer emitter had no wrap engine at
all: an over-80 array literal was either echoed verbatim from
a multi-row source or emitted single-line inline (silently
overflowing).

### Method-call argument lists

- **Two-line paren-aligned packing is strictly two lines.**
  When a call's argument list needs to wrap, the "pack as
  many args as fit on the call line, break at a comma, put
  the rest on one continuation line aligned to the column
  after `(`" shape now applies only when the entire list
  fits on exactly two lines. Longer packed shapes (three or
  more lines with mixed pack-and-break decisions) are no
  longer produced.
- **New paren-aligned one-per-line candidate.** When
  two-line packing does not fit, the formatter emits each
  argument on its own line aligned to the column after
  `(` — the classic `foo(a,\n    b,\n    c)` shape. This
  runs after two-line packing and before the block+4
  one-per-line fallback.
- **Block+4 one-per-line fallback.** When paren-alignment
  itself does not fit, arguments break onto their own lines
  at one indent level past the current line's start column.
- **Nested wraps stay visually contained.** When a nested
  call inside a wrapped argument list overflows and needs
  its own wrap, its continuation column is anchored to the
  current line's leading column plus one indent — no longer
  falling back to the outer method's block indent, which
  previously produced "deep orphan" shapes where an inner
  argument wrapped ~40 columns to the left of the call that
  opened it.
- **Boolean chains inside argument lists paren-align each
  operator.** A `||` or `&&` chain used as a positional
  argument now emits with each operator on its own line
  aligned to the argument's start column, rather than
  packing multiple operators on one continuation line and
  wrapping inside the last operand's method call.

### Bare `x = value` assignments

- **Bare reassignments (`x = value`, no type on the left)
  now wrap at `=` just like `Type x = value` declarations
  do.** When the inline form would exceed 80 chars, the
  formatter breaks the line at `=` and emits the value on
  a continuation line indented one level past the
  statement start. Previously, bare assignments emitted
  inline unconditionally, silently producing over-limit
  lines.
- **Backtrack-on-overflow.** If the inline shape overflows,
  the formatter backtracks and commits the break-at-`=`
  shape unconditionally — matching the behavior for
  variable declarations so a pair of otherwise identical
  right-hand sides formats the same regardless of whether
  a type appears on the left.

### Method chains

- **Multi-segment chain wrapping now covers factory,
  constructor, and instance shapes explicitly.**
  - **Factory chains** (`SomeFactory.method(args)…`):
    when the whole chain does not fit inline, the head
    plus first segment stay on the call line and
    subsequent segments align under the first segment's
    `.`. If that shape does not fit, the chain falls
    back to a paren-indented one-per-line form with all
    segments on their own line one indent past the
    receiver's start column, and finally to a block+4
    one-per-line form.
  - **Constructor chains** (`new SomeType(args)…`):
    head plus first segment on the call line, remaining
    segments dot-aligned under the first segment. Falls
    back to paren-indent and block+4 forms in the same
    way.
  - **Instance chains** (`someInstance.method(args)…`):
    keep the existing dot-aligned tier when the receiver
    fits on the call line.
- **Chain-tail argument wraps re-anchor.** When the final
  chain segment's argument list itself needs to wrap, the
  paren-align base is the chain-continuation column, not
  the outer block indent — keeping the tail argument's
  wraps contained inside the chain's visual band.

### SQL DDL string concatenation

- **`+`-concatenated string chains starting with a SQL
  keyword emit one fragment per line.** When the leftmost
  string operand of a `+` chain begins with one of the
  common DDL/DML keywords (`CREATE`, `INSERT`, `UPDATE`,
  `DELETE`, `SELECT`, `ALTER`, `DROP`, `TRUNCATE`, etc.),
  each subsequent `+ "…"` fragment is placed on its own
  continuation line. This preserves the hand-authored
  one-clause-per-line layout that greedy packing
  previously collapsed into an unreadable single wrapped
  block.

### Class headers with multiple interfaces

- **`implements A, B, C, …` wraps cleanly when the clause
  exceeds 80 chars.** The first interface stays on the
  `implements` line; subsequent interfaces break to their
  own lines aligned under the first interface's start
  column. Previously the formatter emitted the whole
  clause on a single line even when it overflowed.

### Lambda bodies inside method chains

- **Block-body lambdas on a chain-continuation line indent
  their body under the arrow.** A shape like
  `.forEach(x -> { body })` sitting at a chain-continuation
  column now indents body statements to one indent level past
  that column, with the closing `}` aligned back at the same
  column. When the chain-continuation column isn't a multiple
  of 4 (e.g. dot-aligned to a receiver whose name isn't a
  multiple of 4 characters long), both the closing `}` and the
  body-statement indent round UP to the nearest 4-space grid
  boundary so the block stays on the formatter's canonical
  indent grid. Body statements no longer drop to the outer
  statement's block indent (which would place them visually to
  the left of the chain-continuation dots).

### Javadoc `<pre>` blocks

- **`<pre>` block interior preserved verbatim.** Javadoc
  reflow (which fills paragraph lines to near 80 chars)
  now recognizes both the raw `<pre>` and the HTML-escaped
  `&lt;pre&gt;` forms (used when `<pre>` sits inside
  another HTML element and must be escaped). Content
  between `<pre>` and `</pre>` — including ASCII class
  diagrams with box-drawing characters and column-aligned
  layouts — is emitted unchanged.

### Line-comment reflow

- **Balanced fill replaces greedy fill.** When an overlong
  `//` comment needs to reflow across multiple lines, the
  content is distributed roughly evenly across the target
  line count rather than packed to the maximum width on
  line 1 with a short remainder on line 2. This eliminates
  the 1-3 word orphan tail that greedy fill produced when
  total content only slightly exceeded a single line's
  budget.

### Source preservation

- **Author-authored multi-line argument lists that would
  overflow at their remapped column now fall through to
  the wrap engine.** Previously the formatter would echo
  the source's continuation columns verbatim, producing
  the same overflow the source already had. Now, when the
  developer's continuation column would still push a line
  past 80 chars at the new emission position, the
  formatter picks its own wrap layout instead of locking
  the stale column.

### Overflow advisory (`FormatterWarning`)

- **Every wrap site fires a `FormatterWarning` when its
  terminal shape still overflows 80 chars.** Sites
  covered: argument list, binary expression, method
  chain, ternary expression, `=` assignment, variable
  declarator. The advisory names the wrap site, reports
  the maximum on-disk line width, and points at the
  starting line/column of the overflowing construct.
  `format_file.py` surfaces the advisory to stderr so
  adopters see a first-class signal that a source-level
  edit (splitting a literal, renaming a long identifier,
  restructuring an expression) is required — the
  formatter cannot resolve it automatically.

### Enum `permits` / type parameters (P5)

- No change; `enum` type parameters and `permits` clauses
  remain unsupported by the formatter because neither is
  legal Java (JLS §8.9). Sources with these constructs
  raise a `NotImplementedError` from the dispatcher.

## [0.5.3] - 2026-07-07

Adoption-template + formatter release. Closes the
"test-source formatter advisories are toothless" gap by
flipping `maven-checkstyle-plugin`'s
`includeTestSourceDirectory` to `true` in the shared
template, then extends the AST formatter to wrap
enum-header `implements` clauses (previously it only
wrapped `class` and `interface` headers, forcing adopters
to `// CSOFF` markers for long-typed enum declarations).

### Changed

- **`adoption/claude-md-templates/pom-checkstyle-profile.xml`:
  gate `src/test/java` with checkstyle.** Adds
  `<includeTestSourceDirectory>true</includeTestSourceDirectory>`
  to the shared checkstyle profile template. Before 0.5.3,
  the plugin's default (`false`) silently skipped test
  sources — the formatter's `LineLength` overflow
  advisories in `src/test/java` printed at format time but
  never failed a build, so consumers accumulated
  test-source overflows without a forcing function to
  clean them up. This release turns the gate on for all
  consumers on their next `/init-java` run.

### Added

- **Enum-header wrap.** `_emit_enum_declaration` in
  `format_java.py` now mirrors the class-header
  snapshot-and-wrap flow: after emitting `[modifiers] enum
  NAME`, speculatively emit the `implements` clause on the
  same line; if it overflows 80 chars, restore and delegate
  to the existing `_emit_class_header_wrapped` helper
  (which drops the clause to a `start_col + 4` continuation
  line via the P2/P3 cascade). Fills a formatter gap
  surfaced during the `senzing-commons-java` 0.5.3
  adoption: 4 long-typed enum declarations
  (`ExtendedTestOption`, `EnvTestOption`,
  `OtherTestOption`, `PrimaryEnvTestOption`) previously
  had no valid formatter output — every manual wrap was
  reflowed back to single line, forcing `// CSOFF`
  suppressions. Now the formatter wraps them
  automatically. Locked by three new fixtures:
  `tests/fixtures/class_header_wrap/07_enum_implements_wrap/`
  (top-level P2 shape),
  `tests/fixtures/class_header_wrap/08_nested_enum_implements_wrap/`
  (nested enum, `start_col + 4` semantics), and
  `tests/fixtures/class_header_wrap/09_enum_p3_terminal_single_interface/`
  (single super-long interface committing at P3-terminal
  per spec C1 "emit + warn").

### Adopter action required

Consumers upgrading their submodule pin from 0.5.2 to
0.5.3 must:

1. Re-run `/init-java` to pick up the updated template.
   The adoption playbook step 3 wiring will surface the
   one-line delta and prompt to apply it to the local
   `pom.xml`.
2. Run `mvn -Pcheckstyle validate` and resolve any
   pre-existing test-source overflows: either manual
   literal splits (semantically no-op re-splits) or
   project-local `<suppress checks="LineLength"
   files="..."/>` entries in
   `checkstyle-suppressions-local.xml` for sites where a
   split would harm readability more than the overflow.

### Verification

- 660 formatter tests pass (was 657 at 0.5.2); +3 fixtures:
  `class_header_wrap/07_enum_implements_wrap` (top-level
  `PrimaryEnvTestOption`-shaped enum header, P2 shape),
  `class_header_wrap/08_nested_enum_implements_wrap`
  (nested enum inside a class, locking the `start_col + 4`
  continuation column semantics), and
  `class_header_wrap/09_enum_p3_terminal_single_interface`
  (single super-long interface committing at P3-terminal
  per spec C1 "emit + warn").
- Adoption template diff reviewed against maven-checkstyle-
  plugin 3.6.0 parameter docs — `includeTestSourceDirectory`
  is a plugin `<configuration>` parameter, not a system
  property; setting it in `<configuration>` is the
  documented mechanism.
- Round-trip tested against `senzing-commons-java`
  (companion PR #228, consumer-side 0.4.1 → 0.5.3
  adoption): the flag flips 23 previously-silent
  formatter advisories into hard checkstyle violations
  and drives the manual-cleanup follow-up on the
  consumer. The enum-wrap addition eliminates the need
  for `// CSOFF` markers on the 4 long-typed
  `CommandLineOption<T, U>`-implementing enum
  declarations under `src/test/java/com/senzing/cmdline/`.

## [0.5.2] - 2026-07-01

Bug-fix release adding a defensive guard to
`_emit_argument_list`'s source-preserve path so a mechanical
shift-up cannot produce an overflow shape the wrap engine
would have avoided. Narrow, no spec change; findings A–E from
the 0.5.2 investigation remain deferred to 0.6.

### Fixed

- **Source-preserve shift-up produced overflow lines.** When
  `_emit_argument_list`'s source-preserve path shifted a
  shallow-indent continuation up to its target column
  (`paren_align_col + 4` or `block + 4`), the shifted
  continuation could exceed 80 chars even though the source
  fit at its authored (shallower) column. The formatter
  ran the shift unconditionally and only reported the
  overflow via the post-emit advisory — leaving a
  preventable LineLength violation on disk. Fix: compute
  the max shifted line width before committing to
  source-preserve; when the shift would overflow, fall
  through to the wrap engine cascade (`emit_p1` →
  `emit_p2_greedy` → `emit_p4_multi_arg`), which commits
  the first candidate that fits. In practice `emit_p2_greedy`
  (paren-aligned, packed) wins most multi-arg cases; P4
  (one arg per line) only lands when neither prior
  candidate fits.
  The guard is narrow: it only inspects lines produced by
  the mechanical shift-up (source column shallower than
  target). When the source's authored column is at or
  deeper than the target column, the earlier "only shift
  UP" gate short-circuits to preserve the developer's
  chosen indent verbatim — the guard is never reached, and
  overflows in that path still ride the advisory (they
  need manual literal splits, unchanged from 0.5.1).

### Verification

- 657 formatter tests pass (was 656 at 0.5.1; +1 fixture
  `arg_list_wrap/08_shift_up_overflow_declines_source_preserve`
  locks the wrap-engine shape produced when the guard
  declines source-preserve). `condition_wrap/09` (deep-
  indent paren-align with long literal, developer-chosen
  deeper column) remains preserved verbatim as expected.

## [0.5.1] - 2026-06-24

Bug-fix release addressing four formatter defects (five
code-level fixes) surfaced during the 0.5.0 adoption pass
across `senzing-commons-java` and `sz-sdk-java`. All changes
are formatter output fixes; no spec changes.

### Fixed

- **Mid-statement line comments dropped in
  `variable_declarator`.** Comments positioned between `=`
  and the value RHS (e.g. javadoc `// @highlight region="x"`
  snippet markers on text-block assignments) were silently
  dropped by the AST walk, breaking `mvn javadoc:javadoc`
  under JDK 21 when the unpaired `@end region` closers
  failed validation. Fix: source-preserve the `= ...` region
  verbatim when mid-statement comments are detected,
  matching the 0.5.0 treatment of comments inside arg lists.
- **Trailing whitespace bypassed `Emitter.newline()`'s
  `rstrip` in source-preserve paths.** `write_raw_lines`
  intentionally preserves trailing whitespace for text-block
  content but had no opt-in for source-preserved CODE.
  Fix: added `strip_trailing_ws` parameter; all
  source-preserve-code call sites (conditions, arg lists,
  formal parameters, non-javadoc block comments) pass `True`.
- **Array initializer missing space before `{`.** Produced
  `new Type[]{ X }` instead of canonical `new Type[] { X }`
  for some inputs; idempotent on both forms, so the file
  accumulated mixed styles. Fix: emit a single space before
  `array_initializer` children of
  `array_creation_expression`.
- **Item-8 invariant not enforced for multi-arg arg lists.**
  Calls of the shape
  `assertEquals(arg1, longCallThatWraps(...), msg)` jammed
  the third argument onto the wrapped second argument's
  tail line. The 0.5.0 spec described this as
  "width-gate handles it implicitly" but the gate misses
  cases where the line happens to fit under 80 chars by
  coincidence. Fix: explicit
  "previous-arg-multi-row → break before next arg" check in
  both `emit_p1` and `emit_p2_greedy`.
- **Binary positional arg ignored arg-start column.** When
  a multi-arg call's positional argument was a
  `binary_expression`, the binary's continuation operators
  landed at `block + 4` instead of paren-aligning under the
  argument's first operand column. Fix: set
  `paren_align_col` to the arg's start column for the
  duration of a binary-typed positional arg's emit. Narrow
  to direct `binary_expression` (no paren unwrap) to avoid
  the idempotency drift that originally narrowed 0.5.0
  item 10 to single-arg.

### Verification

- 656 formatter tests pass (was 645 at 0.5.0; +10 new
  fixtures across `comment_preservation/`, `arg_list_wrap/`,
  and `array_initializer/`). The first 6 lock the headline
  fixes; the remaining 4 cover edge cases surfaced during the
  PR review pass (block-comment between `=` and value,
  array initializer without `new`, last-arg-multi-row in arg
  lists, idempotency lock for the P4 paren-aligned shape).
- `senzing-commons-java` reformat: 2151 / 2151 tests pass,
  `mvn -Pcheckstyle validate` BUILD SUCCESS, idempotent on
  2nd pass, zero trailing whitespace in source, array
  initializers normalized.
- The sz-sdk-java demo files containing javadoc `@snippet`
  markers no longer lose their `// @highlight` openers;
  `mvn javadoc:javadoc` under JDK 21 succeeds.

## [0.5.0] - 2026-06-23

Expands the formatter from the
"control-flow + grouping paren" wrap surface introduced in
0.4.3 to cover **every place a governing `(` exists**:
control-flow constructs (item 1), for-statement clause
parens (item 5), and single-arg call/constructor parens
whose argument is a binary expression (item 10). It also
adds the **greedy** wrap shape for non-boolean binary
chains (item 3), label/value pair-aligned wrap for the
canonical `toString()` pattern (item 2a), same-method
greedy chain wrap (item 2b), the **ternary paren-aligned
T1/T2/T3 cascade** (items 7 + 9), the
**multi-row-inner-forces-outer-break** invariant (item 8),
**context-aware source-preservation with no-fallback policy**
(item 4), and **comprehensive wrap-engine overflow
advisories** (item 11) so every site the formatter cannot
fit produces a `FormatterWarning` pointing the developer at
the source location to split.

### Changed

- **Spec C6 paren-alignment extended to control-flow required
  parens** (`_emit_parenthesized_expression`, item 1).
  0.4.3 restricted paren-aligned operator
  continuation to grouping parens (developer-authored `(...)`
  around an expression). 0.5.0 extends the rule to the
  syntactically-required parens of control-flow constructs:
  `if (cond)`, `while (cond)`, `for (...)`, `catch (...)`,
  `synchronized (...)`, `switch (...)`. Operator continuations
  inside a multi-line control-flow condition now align under
  the column immediately after the `(` instead of using the
  cumulative `+4` indent. The yields-to-source-preserve
  inversion check (added in 0.4.3) continues to apply — when an
  inner source-preserved arg list has continuation columns
  below the proposed paren-align column, paren-alignment is
  declined and the wrap engine falls back to the cumulative
  `+4` continuation. Implementation: removed
  `_PAREN_NOT_GROUPING_PARENT_TYPES` (the denylist that
  excluded control-flow parents) and simplified the
  `apply_paren_align` computation to always engage modulo the
  inversion check. Three existing fixtures had their expected
  output regenerated to reflect the new continuation columns;
  one new fixture
  (`condition_wrap/10_if_condition_paren_aligned`) locks the
  4-operand `if (a && b && c && d)` paren-align case.

- **Label/value-aware pair-aligned binary `+` wrap** (item 2a).
  When a `+` chain alternates string ↔ non-string with each
  subsequent string literal carrying a delimiter prefix from
  `{" ", ",", ";", "]", ")", "}", "|", ":"}` (the canonical
  Senzing `toString()` "label=[ " + value + " ], " pattern),
  the wrap engine breaks before each subsequent label so every
  continuation line carries one `label + value` pair.
  Continuation column is `paren_align_col` when set, else the
  +4 indent. The first label literal is the line anchor and
  doesn't need a delim prefix — that's the "lenient gate" the
  pattern uses to match the canonical Senzing diagnostic
  string. Tried BEFORE the paren-aligned / greedy candidates
  when the alternation matches. New fixture:
  `binary_wrap/02_pair_aligned_label_value`. The gate's no-
  match path falls through to greedy as before; new fixture
  `binary_wrap/03_pair_aligned_no_match_falls_to_greedy`
  locks the negative case.

- **Same-method method-chain greedy wrap** (item 2b). When
  every segment in a chain shares the same method name (the
  classic `.append(...).append(...).append(...)` pattern),
  the chain wraps with greedy packing instead of P2's strict
  dot-alignment one-per-segment. Each segment packs onto the
  current line until adding the next would overflow, then
  breaks at the dot-aligned column. Keeps multi-`.append(...)`
  builder calls horizontally dense while preserving the chain
  invariant that breaks at segment boundaries (not mid-segment).
  Gated on `_chain_segments_share_method_name` so mixed-method
  chains keep the existing one-per-line wrap. New fixtures:
  `method_chain_wrap/15_same_method_greedy_packs` and
  `method_chain_wrap/16_mixed_methods_keep_one_per_line`.

- **Greedy binary expression wrap for non-boolean operators**
  (item 3). Replaces the prior P2 (break-before-leftmost-only)
  plus paren-aligned one-per-line for `+`, `-`, `*`, `/`, `==`,
  `!=`, etc. The greedy candidate packs as many `OP operand`
  pairs per continuation line as fit within
  `_MAX_LINE - tail_reserve`; breaks at the operator boundary
  when adding the next pair would overflow. Boolean chains
  (`&&` / `||`) keep `emit_paren_aligned` (one-per-line) for
  vertical readability — the spec preference for boolean
  conjunction. Greedy naturally degenerates to one-per-line
  for long operands, so it's a strict improvement over the
  earlier paren-aligned candidate for the non-boolean case.
  New fixture: `binary_wrap/01_greedy_paren_aligned`. Existing
  `condition_wrap/04_expression_statement_tail_semicolon`
  regenerated to reflect the new greedy shape.

- **Context-aware source-preservation with no-fallback
  policy** (item 4). The source-preserve path
  (`_emit_argument_list`) no longer falls back to verbatim
  preservation when its remapped column would overflow.
  Instead it commits at the canonical column rule (governing
  paren → `paren_align_col + 4`; else `block + 4`), fires a
  `FormatterWarning` advisory, and lets checkstyle's
  LineLength surface the overflow — breaking the propagation
  cycle where source-preserved verbatim layouts silently
  re-appeared each format pass. The arg-list semantic opt-out
  expands to lambda / binary / method-invocation: when any arg
  is a multi-row construct of these types, source-preserve
  declines and the wrap engine re-emits the arg via its own
  cascade. The "only shift
  up, never down" idempotency rule preserves developer-chosen
  deeper continuation columns. New advisory message points
  the developer at the literal/expression to split.

- **For-statement clause paren-alignment** (item 5).
  `_emit_for_statement` now re-anchors each clause
  (initializer, condition, update) to `paren_align_col` when
  the header wraps multi-line, instead of source-preserving
  the clauses at their original (possibly stale, possibly
  hand-tuned) columns. Fixes a pre-existing bug where a
  for-loop at deep block indent kept its clauses at the
  source columns even after the surrounding context shifted.
  New helper `emit_header_paren_aligned()` unifies the
  single-row-overflow-fallback and multi-row-source-input
  paths. New fixture:
  `condition_wrap/11_for_loop_clauses_paren_aligned_at_deep_block`.

- **Ternary T1 newline-detection gate** (item 7). The
  `_emit_ternary_expression` T1 candidate (single-line
  ternary) now rejects when ANY nested emit introduced
  newlines — even if the resulting line widths all fit.
  Prevents the "looks single-line in total chars but
  actually wrapped internally" foot-gun where a ternary's
  consequence or alternative contains a multi-line construct
  that satisfies the width check but breaks the "single line"
  semantic the T1 shape promises.

- **Multi-row-inner-forces-outer-break invariant** (item 8).
  After each operand / clause emit in a wrap cascade, if the
  operand's OWN render introduced newlines (a nested
  construct that wrapped multi-line), the next OP/separator
  MUST break to a new line. Same anti-stranding principle as
  0.4.3's Bug 1 fix for method chains, applied generally to
  binary expressions (greedy + pair-aligned + paren-aligned),
  ternary expressions (condition → `?`, `?` → `:`), and
  argument lists (between adjacent args). Prevents the
  operator from visually merging with the wrapped operand's
  tail at the same column.

- **Ternary `paren_align_col` inheritance** (item 9). The
  `emit_paren_t2` / `emit_paren_t3` ternary candidates no
  longer clear `paren_align_col` while emitting the
  consequence / alternative branches. Inner binary chains
  inside ternary branches see the outer ternary's
  paren-aligned context and align their operator
  continuations under the same column the ternary's `?` / `:`
  use. New fixture:
  `ternary_wrap/07_paren_aligned_inherits_to_inner_binary`.

- **Spec C6 paren-align extended to single-arg binary call
  parens** (item 10). `_emit_argument_list` sets
  `paren_align_col` to the column immediately after a
  call/constructor `(` when the single arg is itself a
  `binary_expression`. The inner binary's cascade then sees
  the call's `(` as a governing paren and emits operator
  continuations paren-aligned under that column — covering
  the canonical `super("..." + foo() + "...")` /
  `throw new Exception("..." + arg)` patterns. Scope is
  deliberately narrow (binary args only): lambda, method-
  chain, and object-creation single args don't fire item 10
  because their interaction with `try_priorities` speculative
  emits breaks idempotency. A complementary universal rule
  rejects the binary paren-aligned candidate when any operand
  emits a continuation line shallower than the chain's
  `align_col` — prevents the visual-escape where an inner
  arg-list wrap pulls left past the chain's anchor. New
  fixtures: `arg_list_wrap/02_single_arg_binary_paren_aligned`
  (positive) and
  `arg_list_wrap/03_single_arg_binary_inner_wrap_falls_to_indent`
  (rejection).

### Added

- **Comprehensive wrap-engine overflow advisories** (item 11).
  The `FormatterWarning` advisory channel — previously fired
  only for source-preserve overflows — now also fires when
  the binary, ternary, method-chain, or argument-list wrap
  cascade commits a layout (spec C1 emit + warn) whose
  on-disk widths exceed `_MAX_LINE`. New shared helper
  `_fire_wrap_overflow_advisory` called at each cascade's
  terminal commit point. Per-line on-disk width is computed
  (not the uniform `max_width + tail_reserve`) so the
  advisory matches what checkstyle's LineLength actually
  sees. Speculative emits that rolled back via
  `snapshot()` / `restore()` don't fire — their warnings
  appended would be truncated. Dedupe by source range: when
  a wrap engine that contains another wrap engine which
  already fired (e.g. argument list containing a binary that
  exhausted its own cascade), the outer engine suppresses
  its own advisory — the inner one is more specific
  (smaller source span) and more actionable.

### Verification

- 644 formatter tests pass (was 626 at 0.4.3); +18 fixtures
  and unit tests across `binary_wrap`, `arg_list_wrap`,
  `ternary_wrap`, `method_chain_wrap`, and `condition_wrap`.
- `senzing-commons-java/src/main/java/` consumer trial:
  34 files reformat, `mvn -Pcheckstyle validate` BUILD
  SUCCESS, idempotent on 2nd pass, 0 LineLength violations
  after 18 manual literal splits (the no-fallback policy's
  expected adoption burden — each long literal in the
  reformatted output that couldn't fit was split at a
  word-boundary midpoint, with a couple of cases benefitting
  from extracting a long expression into a local variable so
  the label/value pair could fit on one line).
- Formatter test suite: 2151 consumer JUnit tests pass after
  reformat — no semantic regressions from the layout
  changes.

## [0.4.3] - 2026-06-18

Four formatter bugs caught by a code-review pass over the
0.4.2 reformat in `senzing-commons-java`. One is a regression
introduced by 0.4.2 itself (Bug 1); the other three are
pre-existing bugs that 0.4.2's wrap-engine fixes made more
visible (Bug 2), more frequently encountered (Bug 3), or more
visually conspicuous in the reformatted output (Bug 4). All
four are covered by new regression fixtures and the existing
fixture set continues to pass.

### Fixed

- **Method-chain P1 over-rejects when an inner construct is
  legitimately multi-line** (`_emit_method_chain_wrapped`,
  Bug 1, **regression from 0.4.2**). The Bug 1 fix in 0.4.2
  added per-segment newline detection so chain P1 would
  reject when an inner argument-list wrap broke the chain
  mid-call. That gate was too coarse: it also rejected when
  the segment's args were multi-row because the source was
  authored that way (the arg-list emitter takes the
  source-preservation path) or because the args contain a
  lambda whose body block is intrinsically multi-line. In
  both cases the chain still ends cleanly at the closing
  `)` and subsequent segments attach without breaking
  integrity. Fix: discriminate via `_node_spans_multiple_rows`
  on the segment's `arguments` node (and on any nested
  `lambda_expression` body block); newlines from those
  sources don't mark the chain as broken. Newlines from
  the actual wrap engine still do — the original Bug 1 case
  (long single-source-row chain that wrap-engine breaks via
  arg-list P4) continues to fall through to chain P2 as
  before.

- **Multi-line `if` condition does not trigger Allman brace
  placement** (`_emit_if_statement`, Bug 2, **pre-existing**).
  When the wrap engine breaks an `if`'s condition across
  multiple rendered lines (whether or not the source was
  already multi-row), the opening `{` should go Allman per
  the spec's "Brace Placement / Multi-Line Conditions" rule.
  `_emit_while_statement` had this behavior since 0.4.0;
  `_emit_if_statement` did not. The bug was masked in 0.4.1
  and earlier because the wrap engine produced fewer
  multi-line conditions; 0.4.2's precedence-aware spine
  walk increased the surface area where `&&` / `||`
  continuations land on their own lines, exposing the
  missing Allman switch. Fix: snapshot before condition
  emit, switch to Allman if `emitter.line_count` advances
  during the emit. Note: the if-emitter does NOT also adopt
  `_emit_while_statement`'s source-preserve fast path (which
  emits a developer-authored multi-row condition verbatim
  via `write_raw_lines`) — the if-emitter continues to
  re-render through `_emit_node`, matching its 0.4.1 and
  earlier behavior. Reconciling the two is left as a future
  spec/implementation decision.

- **Paren-aligned operator continuation per spec C6**
  (`_emit_parenthesized_expression` + `_emit_binary_expression`,
  Bug 3, **pre-existing**). When an expression is wrapped in
  _grouping_ parens (developer-authored `(...)` to
  disambiguate precedence), the spec calls for operator
  continuations to align under the column immediately after
  the opening `(`, not the standard cumulative `+4` indent.
  Without this, nested grouping parens produce a "staircase"
  shape where each level adds another `+4` of indent. Fix:
  add a `_paren_align_col` field to `Emitter` that
  `_emit_parenthesized_expression` sets to the column right
  after `(` for grouping parens only (control-flow required
  parens — `if (cond)`, `while (cond)`, `for (...)`,
  `catch (...)`, etc. — are explicitly excluded via the
  `_PAREN_NOT_GROUPING_PARENT_TYPES` set, since their
  continuations follow the existing `+4`-indent rule).
  `_emit_binary_expression` adds a new wrap candidate
  (`emit_paren_aligned`) tried BEFORE the standard P2: if
  paren-alignment fits, commit; otherwise fall through to
  P2 (`+4` single-line continuation) and P3 (`+4` one per
  line). `_emit_ternary_expression` gets the same treatment
  with TWO paren-aligned candidates tried before the
  standard T2/T3: `emit_paren_t2` (break before `?` only,
  with `? consequence : alternative` continuation aligned
  under the outer `(`) followed by `emit_paren_t3` (break
  before both `?` and `:`). Without the paren-T2 candidate,
  a ternary nested in grouping parens whose value branches
  fit together on a continuation line at the paren-aligned
  column was falling through to the standard `+4`-indent T2
  — losing the alignment spec C6 was supposed to produce.

- **Argument list preserves gratuitous multi-row source
  layout when single-line would fit**
  (`_arg_list_takes_source_preserve_path`, Bug 4,
  **pre-existing**). When the source arg list spans multiple
  rows AND its first source line fits at the current
  emission column, `_emit_argument_list` took the
  source-preserve path (`write_raw_lines`) and echoed the
  multi-row layout back verbatim. That logic is right when
  the author's break-points carry meaning (long log messages,
  semantically-grouped args), but produced gratuitous
  `Modifier.isStatic(modifiers)`-style wraps when a prior
  format pass had split a single-arg call across two lines:
  the source's first line is just `(`, trivially fits any
  column, so source-preserve fires even though
  `Modifier.isStatic(modifiers)` (27 chars) would comfortably
  collapse to single-line at the new column.
  Fix: before the `first_line_fits` gate, estimate whether
  the full args would fit single-line at the current column.
  The estimator (`_arg_list_single_line_estimate`) walks the
  arg-list AST, marks `string_literal` / `character_literal`
  / `line_comment` / `block_comment` regions as verbatim,
  collapses whitespace and normalizes comma-spacing
  (`,b` → `, b`) outside those regions, and returns the
  result. The AST walk is what prevents the foot-gun where
  a comma without a following space inside a string literal
  (`foo("name=A,value=B")`) is mistakenly comma-normalized
  and over-estimates the width by 1 per such comma — the
  string-literal contents have to be preserved exactly as
  the emitter would emit them. If the estimate fits at the
  current column, decline source-preservation so the wrap
  engine's P1 candidate produces the canonical single-line
  form.
  Skipped when any arg itself spans multiple rows (a text
  block, a lambda body, a nested wrapping call) — single-
  line is impossible in that case, so source-preservation
  remains the right path. Reordered the function so the
  unconditional preservation triggers (comments, CSOFF)
  fire first and the width-based opt-out applies only to
  the bare width-driven preservation path.

### Changed

- **`_PAREN_NOT_GROUPING_PARENT_TYPES` membership cleanup**
  (`format_java.py`). Removed `catch_formal_parameter` — a
  dead entry that could never match: the node represents the
  `TYPE NAME` inside catch parens and never owns a
  `parenthesized_expression` child (catch's required parens
  are owned by `catch_clause`, which remains in the set).
  The set is now exactly the tree-sitter-java node types
  whose grammar specifies a required-parens
  `parenthesized_expression` child. Note for future
  maintainers: tree-sitter-java does NOT have a separate
  `switch_statement` node — both `switch (x) { case ... }`
  and the JEP-361 `int y = switch (x) { ... }` parse as
  `switch_expression`. The set's `switch_expression` entry
  therefore covers both forms (verified via
  `Language.id_for_node_kind("switch_statement", True)`
  returning `None`).

- **Paren-alignment yields to source-preservation on
  inversion** (`_emit_parenthesized_expression`). Spec C6
  paren-aligned operator continuation (introduced as Bug 3
  in this release) and the arg-list source-preserve path
  could conflict when nested: an outer `(EXPR)` whose
  `EXPR` contains a deeply-nested arg list that
  source-preserves with continuation lines at a column LESS
  than the outer's paren-align column would render visually
  inverted — the outer operator chain (paren-aligned at
  `emitter.column`) appearing MORE indented than the inner
  source-preserved bytes. Fix: before setting
  `paren_align_col`, walk the inner expression tree for
  `argument_list` nodes that `_arg_list_takes_source_preserve_path`
  confirms WILL source-preserve at the proposed column. If
  any such arg list has a continuation line below the
  proposed column, decline paren-alignment for this level
  and fall back to the cumulative `+4` continuation (the
  pre-Bug-3 behavior). Result: paren-alignment fires
  wherever it's safe; source-preservation wins where it
  would otherwise be visually clobbered. The AST-based
  detection (rather than a pure source-text scan) is what
  avoids over-triggering on continuation columns that
  belong to arg lists Bug 4 will collapse — those don't
  actually source-preserve, so their source columns don't
  matter to the inversion check.

### Added

- **Formatter advisory channel** (`FormatterWarning` dataclass +
  `Emitter.warnings` list + `format_source(source, warnings_out=...)`
  parameter). The formatter now collects non-blocking advisories
  during emission and exposes them via an optional `warnings_out`
  list. The CLIs (`format_file.py` and `format_java.py --format`)
  print each advisory to stderr in `file:line:column: WARNING: ...`
  format consistent with editor / `grep` output.
  - Currently emits one advisory shape: "source-preserved arg
    list has continuation at column N below the surrounding
    indent (M); consider splitting the contained literal or
    expression into smaller chunks so the wrap engine can
    re-indent consistently." Fires when `_emit_argument_list`
    takes the source-preserve path AND the source has a
    continuation line landing at a column less than
    `emitter.indent_level * 4`. The classic trigger is a long
    `throw new IOException("…long error message…" + variable)`
    where the developer manually placed the string at a low
    column to fit 80 chars; the string literal can't be
    automatically split (Java syntax doesn't allow a literal
    to span lines, and converting to a text block changes
    semantics), so the developer is the only party who can
    resolve the visual quirk by splitting the literal into
    smaller concatenated chunks.
  - Advisories are filtered to be unique by `(line, column)`
    so speculative wrap-engine re-emission doesn't produce
    duplicates.
  - `warnings_out=None` (the default) silently discards the
    advisory list, preserving the original `format_source`
    API for callers that don't care.

### Tests

Thirteen new golden fixtures, each runs through the harness's
automatic idempotency check, plus 22 new unit tests (18 for the
pure helpers `_estimate_normalize` and
`_arg_list_single_line_estimate`, plus 4 for the new
`FormatterWarning` advisory channel):

- `method_chain_wrap/09_chain_collapses_when_call_fits_single_line`
  — locks the combined Bug 1 + Bug 4 behavior: input
  `cls.getResource(\n    cls.getSimpleName() + ".class").toString()`
  has source-preserved multi-row args inside the chain, the
  whole chain fits single-line at 80 chars, and the
  formatter collapses to a single line. The chain
  discriminator's `_arg_list_takes_source_preserve_path`
  agreement with the arg-list emitter is what makes the
  collapse safe — both predict "single-line" together so
  the chain doesn't get stranded mid-decision.
- `method_chain_wrap/10_chain_with_multiline_lambda_body_inline`
  — chain-P1 over a segment whose args contain a multi-row
  lambda body (`forEach(flag -> { ... })`). Locks the
  intrinsically-multi-line variant of the discriminator
  (`any_multiline_arg=True` path) — chain stays inline,
  doesn't get pulled to dot-aligned P2.
- `method_chain_wrap/11_chain_with_wrap_engine_rewrapped_args`
  — locks the bug-1-shape regression-guard for the case the
  initial Bug 1 fix attempt missed: when the source is
  multi-row but its first line doesn't fit at the chain's
  emission column, the arg-list emitter falls through to the
  wrap engine (P4), which produces multi-line output that
  strands subsequent chain segments. The discriminator must
  reject in that case. Added in follow-up after the first
  code-review pass flagged the gap.
- `method_chain_wrap/12_arg_list_collapses_when_single_line_fits`
  — locks Bug 4 fix in a non-chain context: a single-arg
  call `Modifier.isStatic(\n    modifiers)` that fits
  single-line at the current emission column collapses
  rather than echoing the source's multi-row layout.
  The same fixture also covers a multi-line `if` condition
  whose inner `Modifier.isStatic(modifiers)` calls each
  collapse while the outer `&&`-chained condition still
  wraps (proving the gate is per-arg-list, not per-
  expression).
- `method_chain_wrap/13_arg_list_collapses_with_string_literal_comma`
  — locks the AST-aware width estimator
  (`_arg_list_single_line_estimate`): a call whose args
  include string literals with commas that have no following space
  (`log("err=A,err=B", ..., "second,string", ...)`) lands
  exactly at column 80. The naïve regex-only estimator
  would over-estimate by 1 per such comma and incorrectly
  retain source-preservation; the AST walk skips
  string-literal contents and the gate correctly declines
  preservation so the call collapses single-line.
- `method_chain_wrap/14_long_chain_falls_to_dot_aligned_over_mid_arg_break`
  — locks the chain-P1 segment cap at 2: a 4-segment chain
  whose middle segment has source-preserved multi-row args
  (`Builder.builder().setReader(r).setFormat(\n  fmt).get()`)
  now wraps at the dots (chain P2, dot-aligned, one segment
  per line with collapsed args), NOT chain P1 with the
  trailing `.get()` piled on the continuation line of the
  closing `)`. Matches the design preference "break on
  method chaining (greedily) before breaking on parameter
  names for a method in the chain".
- `allman_braces/20_multiline_if_condition_uses_allman_brace`
  — locks Bug 2 fix: a single-source-row condition that the
  wrap engine breaks now triggers Allman brace.
- `allman_braces/21_multiline_if_condition_nested_uses_allman`
  — same shape for an `else if` chain with both branches'
  conditions wrapping.
- `condition_wrap/08_paren_aligned_operator_continuation`
  — locks Bug 3 fix with nested grouping parens
  (`(a || (b && (!c)))`). Both `||` and `&&` continuations
  paren-align under their respective `(`.
- `condition_wrap/09_paren_align_yields_to_source_preserve_inversion`
  — locks the paren-align-yields-to-source-preserve behavior:
  a deeply-nested boolean assignment containing a chained
  `Boolean.FALSE.equals(...)` call whose outer `(` lands at
  column 32 has a source-preserved arg list whose continuation
  lines sit at columns 28 and 34. The AST-walk inversion check
  detects the col-28 continuation < proposed 32 and declines
  paren-alignment for the outer grouping; `||` and `&&` fall
  back to the standard `+4` cumulative continuation so the
  inner source-preserved bytes nest correctly inside the outer
  operator chain rather than being visually outdented.
  Input == expected is intentional here — like
  fixture 01 above, the regression lock is on
  "formatter does NOT change this layout", not on a
  reformat-shape transformation.
- `ternary_wrap/05_paren_aligned_ternary`
  — locks the spec C6 paren-alignment generalization to
  ternaries: a `return (cond ? ... : ...)` whose value
  branches are too long for single-line aligns `?` and `:`
  under the column immediately after the outer `(`, not the
  standard `+4` continuation indent.
- `ternary_wrap/06_paren_aligned_ternary_t2`
  — locks the paren-aligned T2 candidate (break before `?`
  only, with `? consequence : alternative` continuation
  aligned under the outer `(`). Used when T1 and the
  standard +4 T2/T3 overflow but a paren-aligned T2 fits;
  without this candidate the engine would fall to standard
  `cont_indent` T2 and lose the paren alignment.
- `explicit_constructor_invocation/01_this_args_reserve_trailing_semicolon`
  — locks the tail_reserve fix surfaced by Bug 4. Input has
  source-preserved multi-row args whose single-line estimate
  would render the call at exactly column 80; with the
  trailing-`;` reserve in place, the wrap engine's P1
  candidate correctly rejects (would push to 81) and the
  output falls to paren-aligned one-per-line. Locks the
  parallel-with-`throw`/`return`/`expression_statement`
  convention. Input == expected is intentional here — the
  fixture is a regression lock for "formatter does NOT
  collapse this multi-row call when the `;` would push the
  line to 81", not a reformat-shape test.

### Verification

- 632 standards-repo tests pass (was 597; +13 new fixtures,
  +18 helper unit tests, +4 advisory-channel unit tests).
  One existing fixture
  (`condition_wrap/06_binary_precedence_keeps_atomic`) also
  had its `expected.java` updated to reflect the Bug 2
  Allman-brace correction — its multi-line condition now
  triggers the same Allman placement covered by the new
  `allman_braces/20_multiline_if_condition_uses_allman_brace`
  fixture.
- `senzing-commons-java`: formatter produces a one-time
  format diff (28 files modified — chain inline-recovery
  from Bug 1 fix + Allman brace from Bug 2 fix + paren-align
  from Bug 3 fix + arg-list single-line collapse from Bug 4
  fix); the second pass is idempotent and
  `mvn -Pcheckstyle validate` remains BUILD SUCCESS.

## [0.4.2] - 2026-06-17

Five formatter bugs surfaced by adopting 0.4.1 in
`sz-sdk-java-auto`, plus a SessionStart-hook robustness fix.
Adopters with consumers that already passed `mvn -Pcheckstyle
validate` under 0.4.1 should expect a one-time format diff
under 0.4.2 (the new wrap shapes correct previously-malformed
output for the affected patterns); the second formatter run
is idempotent at the new fixed point.

### Fixed

- **Method chains with arguments now chain-wrap instead of
  argument-list-wrapping** (`_emit_method_chain_wrapped`).
  When a fluent chain like
  `obj.alpha().beta(arg).gamma(arg).build()` overflowed, the
  formatter would try chain-P1 (single line), discover that
  one segment's argument list internally wrapped to keep
  widths under 80, and commit the result — leaving `.` and
  `)` mid-line and stranding args. Fix: chain-P1 tracks per-
  segment newlines and rejects when any segment's emit
  introduced one; the engine then falls through to chain-P2
  (dot-aligned per segment). The same pattern with no-arg
  chains was unaffected and continues to wrap correctly.
- **Binary-expression wrap now respects operator precedence**
  (`_emit_binary_expression`). Previously the left-spine walk
  descended through every `binary_expression` left child
  regardless of operator, so a chain like
  `a == null || b || c` was flattened to a single 4-element
  chain and broken before the leftmost `==` (stranding
  `== null`). Fix: the walk only descends through children
  whose operator shares the root's **precedence group**, so
  higher-precedence sub-expressions (`a == b` under `||`,
  `c * d` under `+`, etc.) stay atomic and the wrap engine
  breaks only at the lowest-precedence operator boundaries.
  A new module-level `_BINARY_OP_PRECEDENCE` table encodes
  the Java operator precedence used for the comparison.
- **Multi-operator expressions with inner parenthesized
  sub-expressions now break at the top-level operator**
  rather than inside the inner parens. Same root cause as
  the chain-args fix: the binary P1 attempt accepted nested
  newlines from a parenthesized sub-expression that wrapped
  internally to fit. Fix: binary P1 now rejects when nested
  emits introduce newlines.
- **Generic class headers with a long first type parameter
  now wrap by breaking after `<`** (`_emit_class_header_wrapped`).
  The previous shape always kept the first type parameter on
  the class declaration line; when that first parameter was
  the long one the line couldn't be brought under 80 chars
  by the formatter — the adopter was forced to a manual
  `// CSOFF` / `// CSON` pair, which the spec explicitly
  forbids as a general escape hatch. Fix: a new P3 shape —
  break right after `<`, each type parameter on its own
  continuation line — engages when the P2 shape (first
  parameter on the declaration line) would overflow.
- **Trailing `// side comments` now stay attached to the
  statement they follow** (`_emit_indented_member_list` and
  `_emit_block`). Per spec C6 ("End-of-line side comments"),
  a `line_comment` that originally sat on the same source
  row as the preceding statement / member is emitted on the
  same emitted line with two spaces of separation. The
  previous behavior put the comment on its own line above
  the next statement, visually re-attaching it to the wrong
  code.
- **SessionStart hook now verifies `origin` points at
  `java-coding-standards` before comparing tags**
  (`adoption/claude-md-templates/claude-hooks-snippet.json`).
  In CI / detached-submodule contexts the hook's
  `cd "${CLAUDE_PROJECT_DIR}/.java-coding-standards"` could
  resolve git operations against the parent repository (the
  submodule `.git` resolving to the parent's gitdir), so
  `git ls-remote --tags origin` returned the parent's tags
  and the hook nudged with the wrong release identifier.
  Fix: an explicit `git remote get-url origin` substring
  check; exits silently when the URL doesn't reference
  `java-coding-standards`. Adopters with existing
  `.claude/settings.json` files carrying the 0.2.5–0.4.1
  hook should re-run `/init-java` — the playbook's
  migration-detection now recognizes the older shape and
  offers to replace it.

### Tests

New golden fixtures (each runs through the harness's
automatic idempotency check):

- `method_chain_wrap/08_chain_with_args_dot_aligned` — locks
  the chain-wrap-over-arg-wrap precedence with a
  builder-style chain whose intermediate calls carry args.
- `condition_wrap/06_binary_precedence_keeps_atomic` — locks
  `a == null || b.isZero() || c.isDestroyed()` wrapping at
  `||` only, with `== null` kept atomic.
- `condition_wrap/07_mixed_precedence_inner_parens_atomic` —
  locks `a * b + (c / d)` breaking at the top-level `+` with
  the inner parenthesized sub-expression staying together.
- `class_header_wrap/06_type_params_break_after_open_angle` —
  locks the new break-after-`<` shape for generic class
  headers whose first type parameter would otherwise force a
  CSOFF.
- `line_comment_reflow/08_trailing_inline_comment_stays_attached`
  — locks `// side comment` attachment across multiple
  statements in a method body.
- `line_comment_reflow/09_trailing_block_comment_stays_attached`
  — locks `/* side comment */` attachment for the
  single-row block-comment variant of the same C6 rule
  (added in follow-up to the initial commit while
  extracting `_attach_trailing_side_comments` to handle
  both comment types consistently).

Fixtures use synthetic class names (`Demo`, `Outer`,
`MyConfigurableEnvironment`, `BaseEnvironment`,
`Initializer`) rather than copying identifiers from any
single consumer project.

### Verification

- 597 standards-repo tests pass (was 591, +6 new fixtures).
- `senzing-commons-java`: formatter produces a one-time
  format diff (26 files modified — chain wraps and
  precedence-aware operator breaks engaging where 0.4.1's
  malformed output had previously committed); the second
  pass is idempotent and `mvn -Pcheckstyle validate`
  remains BUILD SUCCESS.
- `sz-sdk-java`: same shape — 21 files reformat once,
  idempotent on the second pass.

## [0.4.1] - 2026-06-16

Two wrap-engine bug fixes surfaced by adopting 0.4.0 into
`sz-sdk-java` — both produced 81-char overshoots that the
formatter declined to wrap. Each was an off-by-one
`tail_reserve` miss; the fix in each case is a one-line
threshold adjustment plus (for one of them) propagating the
reserve into a nested wrap engine.

### Fixed

- **try-with-resources `) {` reserve missing**
  (`_emit_try_with_resources_statement`): for the
  single-resource form, the parent did not bump
  `tail_reserve` before dispatching to `_emit_resource`. The
  resource emitter's inline-fit check already reserved 1 char
  for the closing `)`, but the additional ` {` (2 chars) that
  the parent appends for the same-line body brace was not
  budgeted. A borderline-fit resource that ended at column 78
  would pass the resource's inline check, then land at 81
  chars on disk after the parent wrote `) {`. Fix: bump
  `tail_reserve` by 2 around the single-resource dispatch.
  Multi-resource form already uses Allman braces (body on its
  own line) so no extra reserve is needed there.

- **Abstract / interface / native method `;` reserve missing**
  (`_emit_method_declaration` + `_emit_formal_parameters`):
  the signature overflow check compared rendered width
  against `_MAX_LINE` (80) without accounting for the
  trailing `;` that gets appended for body-less methods. A
  signature emitting to exactly 80 chars would pass the
  check, then become 81 chars on disk after `;`. Fix: lower
  the fit threshold by 1 when `body is None`, and propagate
  the `tail_reserve` bump into the param-wrap path so the
  inner P1/P2 fit checks also see the reserve. As part of
  this, `_emit_formal_parameters` was generalized to honor
  `tail_reserve` in both its P1 and P2 fit-check comparisons
  — previously they compared against bare `_MAX_LINE` and
  ignored any caller-set reserve.

### Documentation

- Adoption playbook (`adoption/adopt-standards-prompt.md`):
  added a "first-time formatter dependency install" note in
  Step 2 — adopters need
  `python3 -m pip install --break-system-packages --user -r
.java-coding-standards/tooling/scripts/requirements.txt`
  on Homebrew Python (PEP 668), or the equivalent for their
  platform, before the PostToolUse hook and VSCode
  format-on-save will work. The playbook's Step 13
  verification already invokes `python3 format_file.py` and
  expected the deps to be available; without the install
  step the verification fails on a fresh machine. Addresses
  issue #27 (short-term fix only — the longer-term PEP 723
  inline-deps shebang path remains open for a future
  release).
- `docs/faqs/building/java-formatting-standards.md`: matching
  one-paragraph note on the same install step so the FAQ
  search surface covers the question.

### Tests

- New golden fixtures:
  - `method_decl_wrap/04_abstract_method_semicolon_reserve`
    locks the `;` reserve for abstract / native / interface
    methods. Input is the actual sz-sdk-java repro shape
    (`public native int searchByAttributes(String jsonData,
StringBuffer response);` at 81 chars); expected output
    is the paren-aligned P2 wrap.
  - `allman_braces/19_try_with_resources_brace_reserve`
    locks the ` {` reserve for single-resource
    try-with-resources. Input is the actual sz-sdk-java
    repro shape; expected output uses the spec B8
    break-at-`=` form.

### Verification

- 591 standards-repo tests pass (was 589, +2 new golden
  fixtures — each runs through the harness's automatic
  idempotency check too).
- `senzing-commons-java`: 106 files processed, 0 modified
  (clean on both passes — 0.4.0 baseline still steady-state).
- `sz-sdk-java`: the two original 81-char overshoots now
  wrap cleanly; formatter is idempotent at the new fixed
  point.

## [0.4.0] - 2026-06-12

The wrap-priority engine cutover. The formatter now drives every
wrappable construct through a single `try_priorities` cascade
that threads a `tail_reserve` budget through nested contexts —
each enclosing construct (`if`, `while`, `for`,
`expression_statement`, `parenthesized_expression`,
`method_invocation` receiver, `return`/`throw` statements)
reserves chars for the trailing tokens it knows about, so an
inner wrap candidate's effective line budget reflects the FULL
surrounding line, not just the local emission.

This eliminates the long tail of "wrap engine fits locally but
the trailing `) {` / `;` / `).method()` pushes the line past
80" failures that the 0.3.0 wrap cascade left behind. The
consumer adoption gate against `senzing-commons-java` drops
from 51 LineLength violations to 0; sz-sdk-java verifies
117/117 files clean and idempotent.

Highlights:

- **`WrapContext` + `try_priorities`** abstractions in
  `format_java.py`. Replaces the ad-hoc `start_col` arguments
  and snapshot/restore dances scattered through individual
  emitters. Documented in
  `docs/java-coding-standards.md` § "Wrap Priority Engine".
- **`tail_reserve`** push/restore mechanism on the emitter.
  Composes additively: `if (binary) {` reserves `2 + 1 = 3`
  chars (`) {` from the `if`, `)` from the paren-expression)
  so the binary expr's effective max is 77.
- **Method-chain wrap** (P1 single / P2 vertical-aligned
  dots / P3 single-indent fallback) in
  `_emit_method_invocation`. Method-invocation's simple emit
  also propagates `tail_reserve` to its receiver so chains
  inside parenthesized casts wrap correctly.
- **Ternary wrap** (T1 single / T2 break-before-`?` / T3
  break-before-both) in `_emit_ternary_expression`.
- **Binary-expression wrap** with full AST recursion (no
  more raw-source-rest fallback). P1 / P2 break-leftmost /
  P3 break-every-op via `try_priorities`.
- **Condition wrap** for `if`/`while`/`for` — tail_reserve
  bumped for the trailing `) {` / `) STMT` so nested binary
  expressions wrap when needed; for-statement adds an Allman
  brace fallback when `for (...) {` would overflow.
- **Line comment reflow** (spec § "Line Comment Reflow") —
  `//` comments that overflow are greedy-reflowed into
  multiple `// `-prefixed lines at the same indent.
  Directive exemptions (`CSOFF`, `CSON`, `CHECKSTYLE`,
  `SUPPRESS`, `@`-tags) and URL-bearing lines are preserved
  verbatim.
- **Conditional source-preserve** in arg lists — when an
  arg list spans multiple rows in source, preserve the
  developer-authored layout IF the first line still fits at
  the new emission column. When the surrounding indent has
  shifted (e.g. JDT's 2-space → AST's 4-space) and the
  source's first line would overflow, fall through to the
  wrap engine. Comments inside the arg list always force
  source-preserve (the wrap engine can't represent
  comment-between-args). The spec's "Formatted Log and
  Diagnostic Messages" `// CSOFF` / `// CSON` markers also
  force source-preserve via `_is_inside_csoff_region`.
- **Text blocks in indented contexts** (spec B4 full
  enforcement) — triple-quoted text blocks now emit at any
  indent level. The closing `"""` lands at +4 from the
  introducing statement; content lines shift by the same
  delta so the rendered string is byte-for-byte unchanged.
- **Class-header wrap** — when type parameters wrap to
  multiple lines AND the trailing `extends` / `implements`
  is also long, the clauses move to their own continuation
  line(s) instead of overhanging the closing `>` line.
- **Annotation type declarations** (`@interface ...`) and
  comma-separated `for_statement` init/update expressions
  (`for (i = 0, j = 0; ...; i++, j++)`) now emit instead of
  refusing — surfaced by sz-sdk-java adoption.
- **`_PARSER` thread safety** — replaced the module-level
  singleton with a `threading.local` lazy wrapper. Formatter
  is now safe to use from `pytest-xdist`, parallel batch
  formatters, and in-process services.
- **Test infrastructure** — added `tests/test_fixtures.py`
  to auto-discover and verify every fixture pair under
  `tests/fixtures/CATEGORY/CASE/` (the input + expected
  pair) as a live golden test (the existing 70 fixture
  pairs were previously dead data).
  Every golden case ALSO asserts idempotency (format(actual)
  == actual). 28 new fixture cases covering all new wrap
  behaviors. Added unit tests for `WrapContext`,
  `try_priorities`, and `Emitter.tail_reserve`. Total
  passing tests: 578 (up from 463 at 0.3.0).

Review-driven fixes (in this same release cycle):

- **`_emit_resource`** restructured to match spec B8
  preference order — break-at-`=` is now the first fallback
  when the inline form overflows, BEFORE letting the value's
  inner wrap engine fire. The previous behavior could keep
  `try (X r = new Foo(...))` inline (with the value wrapping
  internally) when the spec calls for the break-at-`=` form
  with `X r` on the first line and `= new Foo(...)` on the
  continuation line, with the value emitted single-line.
- **CSOFF scope set** expanded with `switch_block` and
  `switch_block_statement_group`. A `// CSOFF` directive
  inside one colon-form switch case no longer bleeds into
  subsequent cases.
- **Source-text-width shortcuts replaced with speculative
  emission** in `_emit_throws`, `_emit_if_statement`'s
  Tier 1 short-circuit check, and `_emit_variable_declarator`
  steps 1–2. Wrap decisions are now uniformly driven by
  rendered widths, not source-text widths — robust against
  unusual input whitespace and consistent with the rest of
  the wrap engine.
- **`_emit_field_access`** propagates `tail_reserve` to its
  receiver emit. Nested method-chain wrap inside a
  field-access head (e.g. `chain.thing().result.method()`)
  now correctly accounts for the trailing `.field`.
- **`_emit_variable_declarator`** consumes
  `emitter.tail_reserve` in its width calculations, matching
  the rest of the wrap engine's tail-reserve composition.
- **For-statement paren-aligned header wrap** — when the
  for-header is over budget but contains no binary expression
  to wrap (the previous condition-wrap engine relied on
  `&&`/`||`), init/condition/update each move to their own
  line at the column after `for (`, mirroring the
  multi-resource try-with-resources shape.

## [0.3.0] - 2026-06-11

The architectural cutover from the JDT + six-script pipeline
to a pure-Python AST-based formatter built on
`tree-sitter-java`. Same end-user `format_file.py` CLI; same
spec-compliant output; no JDK required at runtime; no
subprocess pipeline. See
`docs/faqs/building/java-formatting-standards.md` ("Upgrading
from 0.2.x") for adopter migration notes.

Highlights:

- **Comprehensive spec** (`docs/java-coding-standards.md`)
  filled in the 25 audit gaps surfaced in planning —
  modern syntax (records, sealed/permits, switch
  expressions, pattern matching, text blocks, lambdas,
  method references), spacing rules, import organization,
  blank-line rules, annotation placement, and several
  existing-rule clarifications.
- **AST formatter** at `tooling/scripts/format_java.py`
  built incrementally over Phases 2a–5g. Calibration gate
  closed at 83/83 fixture MATCH.
- **JDT pipeline removed**: 6 `fix_*.py` override scripts,
  the `tooling/jdt-formatter/` Maven module, the
  `tooling/ide/java-formatter.xml` Eclipse profile, the
  JDT JAR release workflow.
- **Pre-flight** against three real-world Java corpora
  (senzing-commons-java, sz-sdk-java, senzing-api-server —
  ~838 files total). All 838 traverse the formatter end-
  to-end without refusals on the targeted node types.
- **Robustness gates** — fuzz harness verifies round-trip
  AST equivalence + idempotency + error-recovery against
  the consumer corpus. Surfaced and fixed 5 additional
  bugs (C-style array dimensions, multi-line value
  overflow check, for/while header layout decision,
  `<li>` indent classification).
- **Performance gate** — 100-file warm format completes in
  ~150ms (median ~0.9ms / file), 65× under the 10s budget.

Full per-phase notes in the `### Added` section below,
reverse-chronological from Phase 8d.

### Added

- `tooling/scripts/format_java.py` — Phase 2a scaffolding for
  the new canonical AST-based Java formatter. Loads the
  `tree-sitter-java` grammar, exposes `parse_source` /
  `parse_file` / `has_parse_errors`, and stubs `format_source` to
  raise `NotImplementedError`. CLI provides `--check-grammar`,
  `--parse FILE`, and `--version`. The emitter dispatch (the
  actual formatting logic) lands in subsequent phases; this
  commit verifies the grammar pin and the parser wiring only.
- Phase 2b token-stream emission: `Emitter` class (column /
  indent / line tracking, A5-spec trailing-whitespace strip on
  `newline()` and `finish()`, exact EOF-newline guarantee,
  `write_raw_lines()` for B4-spec verbatim multi-line content
  like text blocks), `_emit_node()` dispatcher, and
  `_LEAF_EMITTERS` registry covering 14 leaf node types
  (decimal / hex / octal / binary integer literals,
  decimal / hex floating-point literals, character and string
  literals, `null_literal`, `true` / `false`, `this` / `super`,
  `identifier`, `type_identifier`). The dispatcher raises
  `NotImplementedError` on any node type not yet registered —
  the explicit "this construct isn't supported yet" signal
  during incremental rollout.
- Phase 2c recursive walk: structural emitters for `program`,
  `class_declaration`, `field_declaration`, and
  `variable_declarator`. Also registers the primitive type
  nodes (`integral_type`, `floating_point_type`,
  `boolean_type`, `void_type`) as verbatim emitters. The
  dispatch table (previously `_LEAF_EMITTERS`) renamed to
  `_NODE_EMITTERS` to reflect that it now covers both leaf
  tokens and structural nodes.
  `format_source()` is now FUNCTIONAL for the supported subset:
  a single top-level class with no modifiers / type parameters /
  extends-implements, whose body contains primitive-typed or
  named-typed field declarations with optional literal
  initializers. Anything outside that subset raises
  `NotImplementedError` from the dispatcher (the explicit
  "not yet supported" signal — the formatter never silently
  emits non-spec output). Allman brace placement is enforced,
  with class members packed (no blank lines between fields
  per the "Blank-Line Rules Between Class Members" spec
  section, since Phase 2c doesn't yet handle javadoc).
  `format_source()` also now rejects parse-error input with a
  `ValueError` rather than producing garbled output.
- Phase 2d keyword modifiers: `_emit_modifiers` handler for
  the `modifiers` node, plus dispatch wiring in
  `_emit_class_declaration` and `_emit_field_declaration` so
  classes and fields can carry keyword modifiers (`public`,
  `private`, `protected`, `static`, `final`, `abstract`,
  `volatile`, `synchronized`, `native`, `strictfp`,
  `transient`, `default`). Modifier order is preserved from
  the source; the formatter does not reorder modifiers
  (checkstyle enforces JLS conventional order separately).
  Annotations within `modifiers` (`marker_annotation`,
  `annotation`, etc.) remain refused — they have their own
  per-annotation wrapping rules from the "Annotations" spec
  section and land in a later phase.
- Phase 2e expression emitters: `binary_expression` (space
  around the operator per "Whitespace and Operator Spacing"
  spec section's binary-operator row), `unary_expression`
  (no space between operator and operand), `update_expression`
  (prefix and postfix `++` / `--` forms, no space), and
  `parenthesized_expression` (no spaces inside parens).
  Field-initializer expressions now support arithmetic,
  comparison, boolean, shift, and bitwise binary operators;
  unary negation / `!` / `~`; pre- and post-increment /
  decrement; and arbitrary nesting via parentheses. The
  ternary operator (`condition ? a : b`) still refuses — it
  has just its own multi-tier wrapping rules and lands in a
  later phase.
- Phase 8c Robustness gates — fuzz harness + error-recovery.
  New `tooling/scripts/tests/test_fuzz_corpus.py` exercises
  the formatter against a real-world Java corpus and
  verifies three properties for every file:
  1. **Round-trip AST equivalence** — formatter output
     re-parses to the same named-node-type sequence as
     the input (modulo formatter-allowed normalizations
     like `enum_body_declarations` and `block` brace
     wrapping). Catches emitter bugs that would silently
     change Java semantics.
  2. **Idempotency** — formatting twice produces the same
     output: `format(format(src)) == format(src)`.
  3. **Refusal cleanliness** — declined constructs raise
     a typed exception with a diagnostic; never a
     traceback into formatter internals.
     Plus a six-case parametrized
     `test_broken_input_raises_value_error` for the
     error-recovery property: malformed
     inputs (unterminated class body, malformed condition,
     missing RHS, unbalanced parens, non-Java text) raise
     `ValueError` cleanly; the empty input is a valid Java
     program and formats to `b""`.
     Default corpus: `senzing-commons-java/src/` (~106 files).
     Set `SENZING_JAVA_FUZZ_CORPUS` to an absolute path to
     fuzz against a different / larger corpus.

  The fuzz harness surfaced **five real formatter bugs**
  that landed alongside the harness in this phase:
  - `_emit_variable_declarator` silently dropped C-style
    array dimensions on the variable name
    (`Class<?> params[] = ...` → `Class<?> params = ...`,
    losing the array type). The grammar exposes those as
    a `dimensions` named child of `variable_declarator`;
    the emitter now dispatches it between the name and
    the `=`.
  - `_emit_variable_declarator` had a
    `value_is_multiline: return` shortcut that skipped the
    inline-overflow check. When the multi-line source
    value collapsed to
    a long single line on first emission, the first pass
    kept the over-80 line; the second pass (now seeing a
    single-line value) correctly broke at `=`, causing
    non-idempotency. Removed the shortcut; the overflow
    check now runs regardless of `value_is_multiline`.
  - `_emit_for_statement` chose the brace placement
    based on source-row span, not on the formatter's
    eventual rendered layout. When wrapping inside the
    init / condition / update produced a multi-row
    header from single-row source, the first pass emitted
    same-line brace (wrong) and the second pass switched
    to Allman (correct), causing non-idempotency. Now
    snapshots emitter state before the header and
    switches to Allman when `emitter.line_count` grew
    during emission.
  - `_emit_while_statement` had the same flaw for the
    single-row-source path; applied the same
    `line_count`-grew check.
  - `_javadoc_is_prose_line` only recognized list-item
    markers when `<li>` appeared at position 0 of the
    content. The (common!) leading-indent variant
    `*   <li>...` (extra spaces between `*` and `<li>`
    for visual nesting under `<ol>` / `<ul>`) was
    misclassified as prose; the following non-`<li>`
    line got reflowed into the `<li>` paragraph. Fixed
    by stripping leading whitespace before all the
    structural-marker checks (`@`, `<li>`, block tags,
    etc.).

  One known non-idempotent file is `xfail`-marked in the
  test:
  `senzing-api-server/.../api/services/BulkDataSupport.java`
  hits a method-chain wrap interaction the wrap-priority
  engine doesn't yet handle cleanly. Documented in
  `_KNOWN_NON_IDEMPOTENT` with a description; the day the
  underlying limitation gets fixed the entry can be
  deleted.

  Verification across three corpora:

  - **Default** (senzing-commons-java/src, 106 files):
    453 tests pass.
  - **sz-sdk-java/src** (284 files): 226 pass + 14
    skipped (refusals).
  - **senzing-api-server/src** (448 files): 613 pass + 6
    skipped + 1 xfail (the documented method-chain case).

  Calibration recon: 83/83 MATCH preserved.

  pytest suite: 453 total — 235 baseline (format_java +
  format_file) plus 218 fuzz cases against the default
  corpus.

  Out of scope (Phase 8d+):

  - Performance gate: 100-file warm format < 10s.
  - Method-chain wrap awareness (the BulkDataSupport.java
    fix).
  - Version bump + tag 0.3.0.

- Phase 8b FAQ refresh for 0.3.0 architecture:
  - `docs/faqs/building/java-formatting-standards.md`
    rewritten — replaced the JDT + six-script "Formatter
    pipeline" architecture section with a description of
    the in-process tree-sitter formatter (Emitter /
    dispatch / wrap-priority engine). Replaced the "Running
    the pipeline" section with the new CLI usage (single
    `format_file.py` entry point plus
    `format_java.py --format FILE` for inspection).
    Removed the per-script behavior
    summary list. Added an "Upgrading from 0.2.x" section
    explaining the architectural shift, the one-time
    reformat expected, and the legacy artifacts to delete.
  - `docs/faqs/building/javadoc-reflow-conventions.md`
    updated — replaced the small reference to the old
    `fix_javadoc_*` scripts with a pointer to
    `format_java.py`'s javadoc emitter, which respects the same
    "no orphan words" / "no invented filler" rules by
    design. Updated the "When in doubt" pointer to
    `format_file.py`.
    No code, test, or non-FAQ doc changes. The FAQ MCP
    server picks up the new content on next restart per the
    standard re-index flow.
- Phase 8a Docstring updates + adoption-template refresh:
  - `tooling/scripts/format_java.py` module docstring
    rewritten — the old narrative documented incremental
    rollout phases ("Status (Phase 2z): tree-sitter-java
    is loaded..." and a long list of constructs added by
    phase). Replaced with a concise architecture section
    (Emitter / dispatch / wrap-priority engine), a
    coverage section (every fixture + every consumer
    file traverses; deliberate out-of-scope:
    `module_declaration`), and a CLI section listing the
    new `--format FILE` flags (`--write`, `--check`).
  - `adoption/claude-md-templates/vscode-settings-snippet.json`
    rewritten — removed the
    `java.format.settings.url` entry pointing at the
    deleted `tooling/ide/java-formatter.xml`, simplified
    the orchestrator commentary to describe the in-
    process tree-sitter formatter.
  - `adoption/claude-md-templates/full-section-template.md`
    "Bulk formatting scripts" section rewritten — replaced
    the five-script enumeration with a description of
    `format_file.py` as the single end-user entry point,
    showing how to run it against a file or directory tree.
  - `adoption/adopt-standards-prompt.md` updated — removed
    `.vscode/java-formatter.xml` from the "existing
    standards artifacts" probe list; added a 0.3.0 cleanup
    section listing legacy artifacts to delete when
    upgrading (`.claude/scripts/fix_*.py`, the JDT XML
    profile, the JDT JAR cache, task/hook references). The
    "first formatter run" guidance now describes what to
    expect when upgrading from the 0.2.x pipeline (one-
    time sizeable reformat) vs running 0.3.0+ at the same
    pin (zero modifications).
  - `adoption/verification-checklist.md` updated — the
    bulk-format verification section now shows the
    single-line `Formatter:` output the new orchestrator
    produces, and the "JDT formatter should not run"
    wording in the VSCode section was replaced with a
    cleaner explanation of the redhat.java +
    emeraldwalk.runonsave split.
    No formatter code changes, no test changes. Calibration
    still 83/83; pytest suite still 235.
- Phase 7 JDT pipeline removal — the atomic switch:
  - `tooling/scripts/format_file.py` rewritten as a thin
    orchestrator that resolves target paths via
    `_cli.iter_target_files` and invokes `format_java.format_source`
    in-process per file. Same CLI surface as before
    (positional paths, `--src-dirs`, `--exclude`,
    `--exclude-from`). Mtime is restored on byte-identical
    runs to keep IDE / build-cache hygiene quiet on
    idempotent saves.
  - The six legacy override scripts and their tests deleted:
    `fix_allman_braces.py`, `fix_javadoc_reflow.py`,
    `fix_javadoc_inline_tags.py`, `fix_javadoc_tags.py`,
    `fix_need_braces.py`, `fix_throws_alignment.py`. Their
    behavior is subsumed by `format_java.py`'s emitter
    walk; `format_file.py` no longer subprocess-invokes
    anything.
  - The Eclipse JDT formatter Maven module deleted:
    `tooling/jdt-formatter/` (pom.xml, the JdtFormatter.java
    shim, .gitignore). The XML profile
    `tooling/ide/java-formatter.xml` was deleted with it;
    the `tooling/ide/` directory is now empty and was
    pruned. Consumers no
    longer need a JDK on `PATH` to run `format_file.py`.
  - `.github/workflows/release.yaml` deleted — its only
    purpose was building and publishing the JDT JAR on
    `v*` tag push; the workflow has no remaining function.
    Future tag-driven release automation can be added back
    later if needed (e.g. CHANGELOG-based release notes).
  - `.github/workflows/pytest.yaml` simplified: removed
    the `setup-java@v5` step and the JDT JAR build step.
    CI now only needs Python + the formatter's runtime
    deps from `tooling/scripts/requirements.txt`.
  - `.github/dependabot.yml`: removed the
    `tooling/jdt-formatter` maven-ecosystem entry. The
    repository's only remaining ecosystems are github-
    actions and pip (under `tooling/scripts/` +
    `tooling/scripts/tests/`).
  - Test cleanup: deleted `test_format_file_jdt_pipeline.py`,
    `test_jar_resolution.py`, `test_helpers.py` (a unit
    test for `fix_allman_braces` helpers), and
    `test_idempotency.py` (which iterated each fix\_\*.py
    script over fixtures). Rewrote `test_format_file.py`
    as a smaller, sharper suite focused on the new
    orchestrator's contract (10 tests covering unchanged /
    changed / refused / parse-error / multi-file
    aggregation / mtime-preservation / CLI passthrough).
  - Calibration-recon: 83/83 MATCH preserved.
  - pytest suite: 235 total (225 format_java + 10
    format_file).

  Out of scope for this commit (Phase 8 follow-up):

  - Adoption-template updates under `adoption/` — the
    `/init-java` flow still references the JDT JAR /
    profile / script-pipeline; needs a rewrite to describe
    the new single-file architecture.
  - FAQ refresh under `docs/faqs/building/` — both
    `java-formatting-standards.md` and
    `javadoc-reflow-conventions.md` still document the old
    pipeline.
  - Module / class-level docstrings in `format_java.py`
    and `format_file.py` still describe the migration as
    pending; bump them to "complete" wording.

- Phase 6c switch_expression + record_declaration emitters:
  the last two REFUSED node types from the senzing-commons-
  java pre-flight are now handled, dropping REFUSED to 0/106.
  Switch support (spec B2):
  - `_emit_switch_expression` covers both the statement
    form and the expression form (same node type in
    tree-sitter-java). The `switch (cond)` header keeps
    the cond on its source line; the body opens Allman
    because cases flow on multiple lines.
  - `_emit_switch_block` emits the `{ CASES }` block with
    cases indented `+4` from the block's left anchor
    per spec B2's revised case-indent rule. Source-
    preservation of blank lines between cases.
  - `_emit_switch_rule` handles the arrow form
    (`case LABEL -> body[;]`) with single space around
    `->` per spec B2. Multi-row sources fall through to
    verbatim emission.
  - `_emit_switch_block_statement_group` handles the
    colon form (`case LABEL: stmts...`). One or more
    `switch_label` children stack as fall-through labels
    at the case indent; statements indent `+4` from the
    case label. Each statement emits via dispatch so
    authoritative re-indentation propagates correctly.
  - `_emit_switch_label` emits `case VAL[, VAL...]` or
    `default` (handles both single-value and multi-value
    cases per spec B2's multi-label rule).
  - `_emit_yield_statement` emits `yield VALUE;` for
    Java 14+ switch-expression block-body yields.
    Record support (Java 16+):
  - `_emit_record_declaration` emits
    `[modifiers] record NAME(components) [implements ...]
{ body }` with Allman brace placement (records are
    type declarations like classes).
  - `_emit_compact_constructor_declaration` emits a
    record's compact constructor (`[modifiers] NAME { body
}`) with Allman braces per spec B9.
    Unit-test cleanup: the `test_unknown_node_type_raises`
    test used `switch_expression` as the "intentionally
    unregistered" example; replaced with `module_declaration`
    (which IS intentionally out-of-scope per the plan's
    "module-info.java" exclusion). Calibration-recon: MATCH
    stays 83/83 (no regressions). Pre-flight against the
    senzing-commons-java consumer codebase:
    MATCH 12 / CHANGED 94 / REFUSED 0 / ERROR 0 — every one
    of the 106 consumer files now traverses the formatter
    end-to-end. CHANGED aggregate diff grew (avg +21 / -26
    per file) because the newly-unblocked switch files have
    large reformatting diffs from the spec's stricter case-
    indent rule (case at +4 from switch column, vs the older
    Java convention of case at switch column that consumer
    code currently uses).
- Phase 6b Pre-flight bug fixes — spot-check survey of CHANGED
  files surfaced three real bugs:
  - **Varargs parameter silently dropped**:
    `_emit_formal_parameters` filtered to `formal_parameter`
    children only, so `spread_parameter` (the grammar's
    node type for
    `Type... name` varargs) was excluded — methods like
    `logError(Object... lines)` became `logError()`. Added
    `_emit_spread_parameter` per spec B12 (no space before
    `...`, single space after) and updated the parameter
    filter.
  - **Blank line inserted between leading javadoc and class**:
    `_emit_program`'s blank-line rule emitted a blank between
    any two consecutive top-level children, including a
    `block_comment` (javadoc) and the class it documents. Per
    spec A1 ("Class-level javadoc placement"), the javadoc
    attaches to the type with NO blank between. Fix: when
    `prev` is a `block_comment` / `line_comment`, follow
    source — emit a blank only if the source had one.
  - **IndexError on `@param NAME` with empty description**:
    `_emit_javadoc_block`'s tag reflow accessed
    `desc_lines[0]` without checking for empty
    `desc_lines`. Some
    consumer files have bare `@param NAME` with no
    description (or the description on a continuation line
    that the collector didn't pick up). Fix: short-circuit
    with `emitter.write(star_prefix + tag_prefix.rstrip())`
    when no description was collected.
    Calibration-recon: MATCH stays 83/83 (no regressions). Pre-
    flight against the senzing-commons-java consumer codebase:
    MATCH 0 → 12, CHANGED 90 → 79, ERROR 1 → 0. The 15 REFUSED
    files (14 × `switch_expression`, 1 × `record_declaration`)
    await their respective emitters.
- Phase 6a Pre-flight infrastructure (Step A + Step B groundwork):
  Add the end-user formatter entry point and a batch of
  emitters needed for real consumer code:
  - `format_java.py` CLI gains `--format FILE [--write |
--check]` for single-file formatting. The `--write`
    form rewrites the file in place; `--check` exits 0 if
    compliant / 1 if formatting would change the file / 2
    on parse or refused-construct errors. NotImplementedError
    and ValueError from format_source surface as clean
    diagnostics on stderr.
  - New emitters for `package_declaration`,
    `import_declaration` (including static and wildcard
    `.*` via the named `asterisk` child),
    `scoped_identifier`, `class_literal`,
    `array_initializer`, `element_value_array_initializer`,
    `array_creation_expression`, `array_access`,
    `dimensions`, `dimensions_expr`,
    `synchronized_statement`,
    `explicit_constructor_invocation` (`this(...)` /
    `super(...)`), `extends_interfaces` (on interface
    declarations), and `method_reference` (`Class::method`).
  - `_emit_enum_declaration` now accepts `super_interfaces`
    (enum implementing interfaces);
    `_emit_interface_declaration` accepts
    `extends_interfaces` (interface extending parent
    interfaces); `_emit_formal_parameter`
    accepts modifiers (keyword `final` + parameter
    annotations like `@NonNull`) inline — explicit inline
    emission since `_emit_modifiers` puts annotations on
    their own line (suitable for declarations, not for
    parameters).
  - `_emit_program` orchestrates blank-line separators
    between top-level declarations (one blank after
    `package_declaration`; no blank between consecutive
    imports; one blank between last import and the
    following type declaration; one blank between
    consecutive type declarations).
  - `_emit_class_body_members`,
    `_emit_interface_body_members`,
    `_emit_block`, and method/constructor body
    emitters now preserve source-authored blank lines
    between consecutive members / statements (per spec A2
    blank-line rules; source-preservation captures spec
    A2 implicitly because real consumer code already
    follows the rules). Detection uses
    `next.start_point[0] - prev.end_point[0] > 1`.
  - `_emit_enum_body_members` collects `block_comment` /
    `line_comment` siblings of `enum_constant` nodes as
    "preceding javadoc" groups and emits them above each
    constant — the grammar surfaces these as enum-body
    siblings, not enum_constant children.
  - `_emit_variable_declarator` rebalances its wrap
    decision: it now prefers a clean break-at-`=` form
    over inline-with-value-wrap when break-at-`=` gives a
    single-line value. Order: (1) inline single-line if
    fits; (2) break-at-`=` if single-line value fits at
    the continuation column; (3) inline with value-wrap.
  - `_emit_binary_expression` rest-text emission now uses
    `write_raw_lines` when the source span contains
    newlines (the previous `emitter.write(text)` rejected
    embedded newlines and crashed on consumer code with
    already-wrapped binary expressions).
    Calibration-recon impact: MATCH stays 83/83 (no
    regressions). Pre-flight against the senzing-commons-java
    consumer codebase (~106 Java files under `src/`) now
    shows REFUSED 100% → 14% (only `switch_expression` and
    `record_declaration` remain unhandled in the corpus);
    CHANGED 0% → 85%; ERROR 1 file (an `IndexError` to
    diagnose).
- Phase 5g Wave-3 method-call P4 + binary-expression wrap
  — closes the calibration gate at MATCH 83/83.
  Two interlocking wrap-priority additions for the final
  DIFFER fixture
  (`orchestrator/08_string_concat_spec_layout`):
  - `_emit_argument_list` now emits the spec's P4 form
    (next-line single-indent) when a SINGLE-arg call's
    P1 single-line form overflows 80 chars. Layout:
    `methodName(\n<single-indent>arg)`. The arg is
    emitted at `(indent_level + 1) * 4` (single-indent
    past the call's statement start). The closing `)`
    stays on the arg's last line. P4 fires only for
    single-arg overflow; multi-arg overflow continues to
    use P2 (paren-aligned, comma-packed).
  - `_emit_binary_expression` now uses speculate-
    measure-backtrack. The emitter speculates the
    single-line shape; on overflow it backtracks and
    re-emits with a break BEFORE the leftmost binary
    operator in the chain. The leftmost operand lands on
    its own line; the operator plus the remainder of the
    chain wraps to a continuation at `+4` indent (per
    spec C3 cumulative continuation rule). Implementation
    walks the left-associative grammar tree to find the
    leftmost binary_expression — for `a + b + c + d`
    parsed as `((a + b) + c) + d`, the visually-leftmost
    `+` is the one owned by the deepest left-descendant
    binary_expression. After the leftmost operand and
    operator, the remainder of the expression emits from
    the source text (verbatim) because the source's
    whitespace around remaining operators is already
    spec-compliant for the current corpus.
    Calibration-recon impact: the last DIFFER fixture
    graduated to MATCH. **MATCH 82 → 83 (out of 83). DIFFER
    1 → 0. PARTIAL still 0. MISSING still 0.** The
    calibration gate (verification step 0 in the original
    plan) is now closed: every one of the 83 existing
    fixtures passes byte-for-byte against the spec-compliant
    formatter.
- Phase 5f Wave-3 class headers — `superclass` plus
  `super_interfaces` plus type-parameter wrap on overflow:
  `_emit_class_declaration` no longer refuses `superclass`
  / `super_interfaces` clauses. Two new emitters cover
  the single-line forms — `_emit_superclass` emits
  `extends TYPE`, `_emit_super_interfaces` emits
  `implements TYPE, ...` via the `type_list` child.
  The class-declaration emitter speculates a single-line
  header (modifiers + `class NAME<T1, T2>` + extends +
  implements); if the resulting line exceeds 80 chars, it
  backtracks via `Emitter.snapshot()` / `restore()` and
  re-emits using a new `_emit_class_header_wrapped`
  helper. The wrap shape: first type-parameter on the
  class line after `<`; subsequent type-parameters each on
  their own continuation line at `start_col + 4` (single-
  indent past the class declaration's start column); `>`
  ends the last type-parameter line; ` extends X` and
  ` implements Y, Z` flow on that same line (which fits
  for the fixture's case). The body's opening `{` is
  always Allman for the class declaration; the wrap
  doesn't change brace placement (already Allman). C1
  emit-and-warn applies if even the wrapped form
  overflows. The `permits` clause continues to refuse
  pending a follow-up. Calibration-recon impact: the
  previously-PARTIAL
  `orchestrator/10_long_generic_class_decl_wraps` fixture
  graduated straight to MATCH. MATCH 81 → 82. DIFFER
  unchanged at 1. PARTIAL 1 → 0.
- Phase 5e Wave-3 argument-list source-preservation:
  `_emit_argument_list` now preserves a source-authored
  multi-row argument list verbatim (via
  `write_raw_lines(_node_source_text(node))`) before
  attempting any wrap-priority decision. This handles cases
  like a method call inside a try-with-resources resource
  value whose source already wraps `(\n    "arg" ...)`
  across multiple rows — the formatter respects the
  developer's authored layout instead of collapsing and
  re-wrapping at a different shape. Calibration-recon
  impact: `allman_braces/08_try_with_resources_nested`
  graduated to MATCH. MATCH 80 → 81. DIFFER 2 → 1.
  PARTIAL unchanged at 1.
- Phase 5d Wave-3 variable-declarator wrap at `=`:
  `_emit_variable_declarator` now uses a try-emit-and-
  measure pattern to decide between inline (`NAME = VALUE`)
  and broken (`NAME\n    = VALUE`) forms. The break-at-`=`
  form is the spec's continuation rule for long
  assignments: break BEFORE the `=` operator (per "Line
  Continuation / break before binary operators"); place
  the `=` at the start of the continuation line indented
  `+4` from the statement's indent (single-indent past the
  statement start). New `Emitter.snapshot()` and
  `Emitter.restore()` capture/restore the lines buffer +
  current line + indent; new
  `Emitter.last_lines_max_width(since)` reports the max
  width across all lines
  finalized after a snapshot, so the wrap-priority engine
  can detect overflow. The variable-declarator emitter
  speculates the inline form, measures, and backtracks to
  the break form when any rendered line (accounting for
  the trailing `;` the caller will write) exceeds 80
  chars. Calibration-recon impact: MATCH 78 → 80.
  DIFFER 4 → 2. PARTIAL unchanged at 1. Both
  `orchestrator/09_long_assignment_wraps_at_eq` and
  `/11_long_generic_var_decl_wraps_at_eq` graduated to
  MATCH.
- Phase 5c Wave-3 method-call args wrap (P1 → P2 paren-
  aligned): `_emit_argument_list` now measures the would-be
  P1 single-line width and falls through to P2 (two-line,
  paren-aligned, comma-packed) when P1 would exceed 80
  chars. The P2 emission greedily packs args onto the call
  line until the next arg would overflow, then breaks to a
  continuation line at the column right after `(` and
  continues placing args there. Per spec "Method Call
  Arguments / Placement (in priority order by line length)".
  Two fixture `expected.java` files were also regenerated
  as part of this commit because their pre-spec output used
  the legacy JDT-style single-indent continuation (which
  the spec explicitly calls out as the wrong-shape anti-
  pattern in "Method Call Arguments / Anti-pattern"):
  `orchestrator/01_user_failure_cases` and
  `orchestrator/03_long_line_wrapping`. The third method-
  call fixture (`orchestrator/08_string_concat_spec_layout`)
  still DIFFER — it needs P4 form (next-line single-indent)
  plus binary-expression `+`-wrap on the long-string first
  arg; that combination lands in a later phase. P3 (paren-
  aligned, one arg per line) and P4 (next-line single-
  indent) are not exercised by the current corpus apart
  from fixture 08 and remain TODO. Calibration-recon
  impact: MATCH 76 → 78. DIFFER 6 → 4. PARTIAL unchanged
  at 1.
- Phase 5b Wave-3 multi-line-header Allman + Tier-1 width
  fallback: three brace-placement decisions now hinge on
  source span / measured width:
  - `_emit_while_statement` switches to Allman brace when
    the `condition` (`parenthesized_expression`) spans
    multiple source rows. Per spec
    "Brace Placement / Exception: Multi-Line Conditions".
    The developer-authored condition layout is preserved
    verbatim from source.
  - `_emit_for_statement` switches to Allman brace when
    the for-header (init / condition / update bundle)
    spans multiple source rows. Detection compares the
    body's start row to the for-keyword's start row; when
    they differ, the header is emitted verbatim from
    source bytes (paren-aligned continuation lines from
    source, semicolon separators preserved).
  - `_emit_formal_parameters` now preserves source-
    authored multi-line parameter lists (when the params
    node spans multiple rows, emit verbatim via
    `write_raw_lines`). Method bodies are already Allman,
    so this combines naturally to produce the spec's
    multi-line-params-with-Allman shape.
  - `_emit_if_statement` Tier-1 short-circuit collapse
    now gates on a measured width check: if the would-be
    Tier-1 line (leading indent + `if ` + condition
    source + ` ` + short-circuit statement source) exceeds
    80 chars, fall back to Tier 2 (braced). Also inhibits
    Tier 1 when the condition spans multiple rows (no
    Tier 1 form makes sense for a multi-row condition).
    New shared helper `_node_spans_multiple_rows(node)` —
    used by all four call sites. Calibration-recon impact:
    six previously-DIFFER fixtures graduated to MATCH —
    `allman_braces/04_method_wrapped_params`,
    `allman_braces/05_while_multiline_condition`,
    `allman_braces/06_for_wrapped_header`,
    `allman_braces/10_case5_cleanup_buggy_split`,
    `need_braces/09_long_short_circuit_uses_braces`, and
    `need_braces/13_braced_short_circuit_too_long_kept`.
    MATCH 70 → 76. DIFFER 12 → 6. PARTIAL unchanged at 1.
- Phase 5a Wave-3 throws-clause wrap-priority (start of the
  wrap-priority engine): `_emit_throws` now measures the
  would-be single-line P1 width (caller's leading-indent
  column + `throws ` + sum of type source widths +
  comma-space separators) and chooses between P1 (single
  line) and P2 (one type per line, column-aligned with the
  first type after `throws `). When P1 overflows 80 chars,
  the emitter falls through to P2 — each type on its own
  line at `cont_col = start_col + len("throws ")`; each
  line but the last carries a trailing `,`. The P3/P4
  fallbacks (next-line double-indented if even P2 overflows
  the column-aligned line; CSOFF/CSON warning emission) are
  not exercised by the current corpus and remain TODO
  pending fixtures. Calibration-recon impact: all five
  throws-overflow fixtures graduated to MATCH —
  `throws_alignment/04_multi_exception_wraps_column_aligned`,
  `throws_alignment/05_compact_packed_input_re_aligns`,
  `throws_alignment/07_already_correct_idempotent`,
  `throws_alignment/12_constructor_throws_wraps_column_aligned`,
  and
  `orchestrator/13_throws_clause_multi_exception_wraps_column_aligned`.
  MATCH 65 → 70. DIFFER 17 → 12. PARTIAL unchanged at 1.
- Phase 4b Wave-2 javadoc reflow port: `_emit_comment` now
  dispatches block comments whose text begins with `/**`
  to the new `_emit_javadoc_block` emitter, which ports the
  text-level transforms from the legacy three-script
  pipeline (`fix_javadoc_reflow.py`,
  `fix_javadoc_inline_tags.py`, `fix_javadoc_tags.py`) onto
  tree-sitter-identified comment ranges. Behaviors:
  - Plain prose paragraphs (consecutive `* TEXT` lines not
    starting with `@` / `<li>` / block HTML / `{@snippet`)
    are reflowed to fill lines near 80 chars under the
    orphan-or-overlong gate: reflow fires when ANY line
    exceeds 80 chars OR when a paragraph has an awkward
    orphan continuation (next line's first word could fit
    on the previous line). Balanced paragraphs whose lines
    fit and have no orphan are emitted verbatim — the
    formatter doesn't churn developer-authored breaks just
    because lines happen to be short.
  - `{@link}` / `<code>` / similar inline-tag lines act as
    paragraph BOUNDARIES (per the legacy
    `fix_javadoc_reflow.py` rule). They emit as singletons
    while adjacent prose sub-paragraphs are reflowed
    independently. If ANY line in the surrounding
    paragraph overflows 80 chars, the whole paragraph
    reflows together (the legacy
    `fix_javadoc_inline_tags.py` fallback).
  - `@param NAME desc` / `@return desc` / `@throws Type desc`
    descriptions are reflowed under the same orphan-or-
    overlong gate. Continuation lines align with the
    description's start column (one space past `NAME` /
    `Type`, or one space past `@return`).
  - `<pre> ... </pre>` interior content is preserved
    verbatim — never reflowed (the spec carves out code
    examples).
  - `{@snippet ...}` directives and their continuation
    `file="..."` lines emit verbatim (checkstyle's
    `@snippet` ignorePattern grants them an 80-char
    exemption).
  - Comment delimiters (`/**`, `*/`), blank `*` separator
    lines, and standalone block HTML openers / closers
    (`<p>`, `<ul>`, etc.) emit verbatim.
    Output re-indents to the formatter's authoritative
    `emitter.indent_level` regardless of the source's leading
    indent. Calibration-recon impact: ten previously-DIFFER
    javadoc fixtures graduated to MATCH
    (`javadoc_inline_tags/01_link_tag_paragraph` and `/02`;
    `javadoc_reflow/01_orphan_continuation_reflowed`, `/02`,
    and `/05`; `javadoc_tags/01_param_orphan`, `/02`, `/03`,
    `/05`, `/06`, `/07`). The eleventh fixture,
    `javadoc_reflow/06_at_param_skipped`, had its
    `expected.java`
    regenerated as part of this commit — the fixture's
    pre-spec expected output reflected the intermediate state
    after the legacy `fix_javadoc_reflow.py` ran alone
    (which intentionally SKIPS `@param` tags), not the
    unified pipeline's final output (where the subsequent
    `fix_javadoc_tags.py` collapses a fitting `@param`
    description to one line). MATCH 54 → 65. DIFFER 28 → 17.
    PARTIAL unchanged at 1.
- Phase 4a Wave-2-prep fixture cleanup: nine more javadoc-\*
  fixture `expected.java` files updated to expand their
  incidental inline-`{}` method / class / constructor bodies
  to the spec's Allman form. Same drift category as Phase 3b
  (the inline-body shape doesn't match what the spec
  requires); these fixtures were missed by the original
  Phase 3b survey because their primary DIFFER reason was
  the javadoc-content reflow, which masked the secondary
  body-shape drift in the diff summary. Updating them now
  removes one layer of noise from each fixture's diff so
  that when the Wave-2 javadoc-reflow port lands, the
  remaining diff is purely about the javadoc content
  itself. Fixtures updated:
  `javadoc_inline_tags/01_link_tag_paragraph`,
  `javadoc_inline_tags/02_code_tag_paragraph`,
  `javadoc_reflow/02_inline_tag_line_preserved_prose_reflows`,
  and `javadoc_tags/01_param_orphan`,
  `javadoc_tags/02_return_orphan`,
  `javadoc_tags/03_throws_orphan`,
  `javadoc_tags/05_multiple_tags`,
  `javadoc_tags/06_long_param_name_alignment`, and
  `javadoc_tags/07_single_line_param_overshoots_eighty`.
  No formatter
  changes in this commit; fixture-only. Calibration counts
  unchanged: MATCH 54, DIFFER 28, MISSING 0, PARTIAL 1.
- Phase 3b fixture-vs-spec drift cleanup (Wave 1 — fixtures):
  nine fixture `expected.java` files updated to match the
  current spec where they encoded pre-spec JDT-era output.
  Per the plan's calibration-gate guidance ("Resolve any
  drift by either tightening the spec rule or updating the
  fixture"), the spec is correct in each case and the
  fixtures move. The drifts:
  - `allman_braces/11_if_with_inline_comment` — fixture
    had one space between `{` and `//`; spec C6 requires
    exactly two. (Formatter behavior was already correct
    in Phase 3a; this commit retires the off-by-1-byte
    DIFFER.)
  - `allman_braces/14_static_initializer` — fixture had
    same-line `static {`; spec B10 requires Allman
    (`static` and `{` on separate lines).
  - `allman_braces/18_enum_constant_body` — fixture had
    same-line `ALPHA {`; spec B9 requires Allman body
    opening for enum-constant anonymous bodies.
  - `need_braces/22_braced_short_circuit_with_paired_else_kept`
    — fixture had `}\n        else {` (uncuddled else);
    spec C5 requires cuddled `} else {`.
  - `throws_alignment/13_annotation_with_comma_args` —
    fixture had `@MyAnno(a=1, b=2)` (no spaces around `=`
    in annotation arguments); spec A4 requires single
    space on each side of assignment-style operators in
    `element_value_pair` nodes.
  - `javadoc_inline_tags/03_already_reflowed_idempotent`,
    `javadoc_inline_tags/04_pre_block_preserved`,
    `javadoc_reflow/06_at_param_skipped`, and
    `javadoc_tags/04_already_compact_idempotent` — each
    had `public class Foo {}` (or
    `public int doThing(int input) { return 0; }`)
    single-line/inline-`{}` body shapes for the test's
    otherwise-incidental class/method body; the spec
    requires Allman expansion of all type and method
    bodies regardless of contents. The javadoc content
    in each fixture was already correct, so the brace-
    shape update alone unlocks them.
    Calibration-recon impact: all 9 updated fixtures graduated
    to MATCH. MATCH 45 → 54. DIFFER 37 → 28. PARTIAL unchanged
    at 1. After Wave 1, MATCH is 65% (54/83); the remaining
    DIFFER fixtures all hinge on the wrap-priority engine
    (Wave 3) or the javadoc reflow port (Wave 2).
- Phase 3a-2 nested type-declaration brace indentation fix:
  `_emit_class_declaration`, `_emit_interface_declaration`,
  and `_emit_enum_declaration` previously emitted the
  opening `{` and closing `}` of their type body without
  `write_indent()`, so nested declarations (inside an outer
  class body) had column-0 braces instead of indented
  braces matching the type-name column. The fix adds
  `emitter.write_indent()` before each brace emit. Also
  removed the trailing `emitter.newline()` from each
  declaration emitter — it was redundant with `finish()`'s
  EOF-newline guarantee for top-level types, and produced
  a stray blank line between an inner type's closing `}`
  and the outer's closing `}` when nested (the parent's
  `_emit_class_body_members` loop adds the line
  terminator). Defect was latent — no currently-MATCH
  fixture exercised nested type declarations, but the four
  `javadoc_*` fixtures that contained `public class Foo {}`
  inner-class bodies were emitting visibly broken output.
- Phase 3a real formatter bug fixes (three bugs surfaced by
  DIFFER-fixture diagnosis after Phase 2z):
  - Tier 1 short-circuit collapse no longer fires on an
    `if_statement` that is the `alternative` of a parent
    `if_statement` (i.e. an `else if` branch). Per spec
    "Short-Circuit Conditionals / `if`/`else` pairs always
    use braces" — once any branch in an if/else chain has
    an `else`, every branch is braced, INCLUDING
    intermediate `else if` branches whose body would
    otherwise be Tier-1-eligible. New helper
    `_is_else_branch_if(node)` performs the check; the
    Tier 1 condition in `_emit_if_statement` adds it as a
    third clause. (Tree-sitter Node objects don't support
    Python `is` identity since each accessor returns a
    fresh wrapper; comparison uses `==` which the binding
    implements as structural equality on the underlying
    node id.)
  - Tier 1 collapse from a source Tier 2 block is now
    inhibited when the developer authored a blank line
    between the opening `{` and the short-circuit
    statement. The blank line is a deliberate visual-
    separation cue that single-line form would erase. The
    `_short_circuit_body` helper now compares the brace's
    source row to the statement's row and returns None
    (refusing collapse) when there is at least one empty
    line between them.
  - `_emit_block` now preserves a developer-authored blank
    line between the opening `{` and the first statement
    AND emits inline side-comments on the brace line. A
    `line_comment` or `block_comment` child whose source
    row equals the opening `{`'s row is emitted on the
    same line as the brace, separated by exactly two
    spaces per spec C6 ("End-of-line side comments").
    Subsequent statements emit on their own lines as
    normal.
    Calibration-recon impact: two previously-DIFFER fixtures
    graduated to MATCH:
    `need_braces/18_braced_else_if_chain_kept` and
    `need_braces/19_braced_short_circuit_with_blank_line_kept`.
    MATCH 43 → 45. DIFFER 39 → 37. PARTIAL unchanged at 1.
    The third targeted fixture
    (`allman_braces/11_if_with_inline_comment`) remains DIFFER
    by exactly 1 byte — the fixture has one space between `{`
    and `//`, the spec C6 rule requires two, and the formatter
    now emits two. Fixture-vs-spec drift; the fixture itself
    needs updating in the Wave-1 fixture-cleanup commit.
- Phase 2z enum constants with anonymous bodies:
  `_emit_enum_constant` now dispatches the optional body
  rather than refusing it. Per spec B9 ("Enum Constant
  Bodies"), the body opens on its OWN line (Allman braces),
  NOT same-line like C8 anonymous-class expressions — even
  though the body is structurally a class body, here it's
  the continuation of a top-level enum constant declaration
  rather than an inline expression, and the spec's "Brace
  Placement / Allman Style" rule applies. Body content uses
  standard class-body member emission via
  `_emit_class_body_members`, so method declarations inside still take
  their normal Allman brace placement. The body opens at
  the constant's indent column (via `write_indent()`), body
  members indent one level deeper, and the closing `}`
  returns to the constant's column. The trailing `,` or `;`
  separator continues to be emitted by the parent
  `_emit_enum_body_members`, which attaches naturally to the
  constant's last token (closing `)` of arguments, closing
  `}` of body, or identifier). Combined form (constructor
  arguments AND body — `PLUS("plus", 1) { ... }`) supported.
  Calibration-recon impact: the previously-PARTIAL
  `allman_braces/18_enum_constant_body` fixture graduated
  out of PARTIAL but landed in DIFFER, not MATCH — the
  fixture's `expected.java` uses pre-spec SAME-LINE braces
  (`ALPHA {`) for enum-constant bodies, contradicting the
  current spec B9 rule. The fixture itself needs updating
  as a separate calibration-cleanup pass. PARTIAL 2 → 1,
  DIFFER 38 → 39.
- Phase 2y anonymous classes on object creation:
  `_emit_object_creation_expression` now dispatches the
  optional `class_body` named child rather than refusing it.
  Per spec C8 ("Anonymous Classes"), the opening `{` stays
  SAME-LINE with `new TYPE(ARGS)` (anonymous classes are
  expressions, not top-level declarations, so they don't take
  Allman braces). Body content uses the standard class-body
  member emission via `_emit_class_body_members`, so methods
  inside the anonymous body still take their normal Allman
  brace placement (the C8 same-line rule applies only to the
  anonymous-class opening brace itself, not to members
  nested inside). The closing `}` aligns with the
  surrounding statement's indent (the emitter's current
  indent level), followed by whatever syntactic terminator
  the surrounding expression requires — `;` for an
  assignment, `)` for end-of-call, `,` for next argument,
  etc. — emitted by the caller. Calibration-recon impact:
  the previously-PARTIAL `allman_braces/13_anonymous_class`
  fixture graduated to MATCH. MATCH 42 → 43.
- Phase 2x type parameters on declarations: three new emitters
  cover the single-line `<T>` / `<T, U>` / `<T extends Foo>` /
  `<T extends Foo & Bar>` / `<@Ann T extends Foo>` shapes per
  spec B11. `_emit_type_parameters` emits the `<...>` list
  with comma-space between parameters per spec A4
  ("Whitespace and Operator Spacing"); `_emit_type_parameter`
  handles a single parameter (optional annotation(s),
  identifier, optional `type_bound`) with single-space
  separators; `_emit_type_bound` handles `extends Type` and
  multi-bound `extends A & B & ...` with single space around
  `extends` and around `&` per spec B11 / A4. The four
  declaration emitters that previously refused
  `type_parameters` now dispatch through:
  `_emit_class_declaration` and `_emit_interface_declaration`
  emit `<...>` immediately after the type name with no
  intervening space; `_emit_method_declaration` and
  `_emit_constructor_declaration` emit `<...>` BEFORE the
  return type / constructor name, with a single space after
  the closing `>`. `_emit_enum_declaration` continues to
  refuse `type_parameters` defensively (Java forbids generic
  enum declarations). The B11 multi-line wraps (P2 paren-
  aligned with the first parameter, P3 next-line single-
  indented with each parameter on its own line, plus the
  bound-clause-overflow `&` alignment) land with the wrap-
  priority phase. Calibration-recon impact: the
  previously-PARTIAL
  `throws_alignment/11_generic_type_parameter_in_throws`
  fixture moved straight into MATCH. MATCH 42 → 43.
- Phase 2w try-with-resources: new
  `_emit_try_with_resources_statement` and `_emit_resource`
  emitters cover both shapes from spec B8. A single resource
  that fits on one line keeps the opening `{` same-line:
  `try (Resource r = expr) {`. Multi-resource is ALWAYS
  multi-line — each resource on its own line, subsequent
  resources paren-aligned with the first (the column right
  after `try (`), `;` between resources but not after the
  last, and the opening `{` on its own line (Allman) because
  the try condition spans multiple lines. `catch_clause` and
  `finally_clause` children cuddle with the body's closing
  `}` the same way they do for plain `try_statement`. The
  Java 9+ shorthand resource form (an effectively-final
  variable used directly without a `Type name = ` prefix)
  refuses cleanly with a specific diagnostic; support lands
  later. The break-on-`=` wrap for an individual resource
  that overflows its own line (single-resource P2+, or
  recursive promotion inside a multi-resource block) lands
  with the wrap-priority phase. Calibration-recon impact: the
  two remaining MISSING fixtures (both
  `try_with_resources_statement`) cleared. MATCH 40 → 42,
  MISSING 2 → 0. Every fixture in the existing surface now
  RUNs through the formatter — remaining differences are all
  DIFFER or PARTIAL (wrap-priority, javadoc reflow,
  side-comment attachment, refused constructs like generic
  type parameters, and fixture-vs-spec drift cleanups).
- Phase 2v lambda expressions (single-line form): new
  `_emit_lambda_expression` handles `PARAMS -> BODY` with
  single space on each side of `->` per spec B5. The
  parameters field can be a bare `identifier` (single
  inferred-type param: `s -> body`), an
  `inferred_parameters` node (multi inferred-type:
  `(x, y) -> body`), or a `formal_parameters` node
  (explicit-typed: `(int x) -> body`). The body can be
  any expression OR a `block`; block bodies dispatch
  through the existing `_emit_block` which uses
  same-line opening brace per the spec's same-line-brace
  bullet for lambda expressions. New companion emitter
  `_emit_inferred_parameters` handles the `(x, y)` shape
  with comma-space separator. Phase 2v emits the
  single-line form unconditionally; the universal `->`
  placement rule from spec B5 (breaking before `->`
  when the parameter list itself wraps) and the
  multi-line lambda body wrap rules land with the
  wrap-priority phase. Calibration-recon impact: the
  single `lambda_expression` fixture moved out of
  MISSING straight into MATCH. MATCH 39 → 40, MISSING
  3 → 2.
- Phase 2u wildcard + enum declarations:
  `_emit_wildcard` handles `?`, `? extends Foo`, and
  `? super Foo` with single space around the bound
  keyword per spec A4 ("Whitespace and Operator
  Spacing"). `_emit_enum_declaration` emits
  `[modifiers] enum NAME { body }` with Allman braces
  (declaration-level per the spec's "Brace Placement /
  Allman Style" section). `_emit_enum_body_members`
  splits the body into the enum-constants block and any
  non-constant members (typically a constructor and
  private fields wrapped in `enum_body_declarations`).
  Each constant emits on its own line per spec A2/B9
  with a trailing `,` separator; the last constant
  gets `;` (always emitted regardless of whether more
  members follow). One blank line separates the
  constants block from any following non-constant
  members per spec A2. `_emit_enum_constant` emits
  `[modifiers] NAME [(arguments)]` and refuses
  enum_constants with anonymous class bodies
  (`PLUS { ... }`) — that combined form lands with the
  anonymous-classes phase. Calibration-recon impact:
  MISSING dropped from 5 to 3 (the 1 wildcard and 1
  enum fixtures unblocked); they landed in DIFFER
  rather than MATCH due to fixture-vs-spec drifts
  (enum fixture pre-dates spec B9's Allman rule for
  constant bodies; tracked as calibration-phase
  followup). PARTIAL bumped by 1
  (`enum_constant with anonymous body` for the same
  fixture).
- Phase 2t type-use annotations: new `_emit_annotated_type`
  handler for the `annotated_type` node type, which the
  grammar uses to wrap `@Annotation TYPE` inline forms in
  contexts like throws clauses, generic type arguments, and
  return types. Per spec A3 ("Type-use annotations"):
  annotation sits inline immediately before the type with a
  single space between them, no own-line emission.
  Calibration-recon impact: both `annotated_type` fixtures
  unblocked from MISSING; MATCH 38 → 39, MISSING 7 → 5.
- Phase 2s interface declarations + abstract methods:
  `_emit_interface_declaration` emits
  `[modifiers] interface NAME { body }` with Allman
  braces (matching the spec's "Brace Placement / Allman
  Style" bullet for interface definitions).
  `_emit_interface_body_members` mirrors the existing
  class-body member emission. `constant_declaration`
  registered to reuse `_emit_field_declaration` since the
  grammar shapes are identical: optional modifiers, type,
  one or more variable declarators, trailing semicolon.
  `_emit_method_declaration` extended to handle the
  abstract-method case (no `body` field): emits the
  signature plus an optional throws clause followed by a
  trailing semicolon, with the indented throws-line
  carrying the `;`, no Allman braces. Refuses
  `type_parameters`, `extends_interfaces`, and `permits`
  clauses on the interface header — those land with the
  "Class Headers" wrap-priority phase. Calibration-recon
  impact: all 4 `interface_declaration` fixtures moved
  straight into MATCH; the formerly-deferred
  abstract-method case is now supported. MATCH count
  bumped 34 → 38 of 83 fixtures.
- Phase 2r constructor declarations + static initializers:
  `_emit_constructor_declaration` handles the
  `[modifiers] NAME(params) [throws] { body }` shape with
  Allman braces per the spec's "Brace Placement / Allman
  Style" section (which lists constructor definitions
  alongside method definitions). Constructor body
  (`constructor_body`) is emitted inline by the same
  loop pattern method_declaration uses — no separate
  `constructor_body` entry in the dispatch table.
  `_emit_static_initializer` emits `static\n{\n    body\n}`
  with Allman braces per spec B10 ("Static and Instance
  Initializer Blocks": declaration-level, not control
  flow, so Allman). Refuses constructors with type
  parameters (`<T> A()`) until the generic-types phase.
  Calibration-recon impact: 3 fixtures moved out of
  MISSING (2 constructor + 1 static_initializer); all 3
  landed in DIFFER rather than MATCH because of small
  formatting drifts in the fixtures or the body content
  itself. Notable finding for the calibration phase: the
  `allman_braces/14_static_initializer` fixture's
  `expected.java` shows `static {` (same-line brace)
  rather than the spec-mandated Allman shape — the fixture
  pre-dates the Phase 1 spec edits and needs updating to
  match B10. Captured as a calibration-phase followup.
- Phase 2q short-circuit Tier 1 collapse + brace synthesis
  in `if_statement`: per the spec's "Short-Circuit
  Conditionals" section, `_emit_if_statement` now collapses
  `if (x) [{] return; [}]` (any combination of input forms)
  to single-line braceless Tier 1 (`if (x) return;`) when
  the consequence is exactly one short-circuit statement
  (`return`, `continue`, `break`, `throw`) AND there is no
  `else` clause. Per the spec's "`if`/`else` pairs always
  use braces" rule, the presence of any `else` inhibits
  Tier 1. Non-block bare-statement bodies that are NOT
  short-circuit (e.g. `if (x) y = 1;`) are wrapped in
  braces via the new `_emit_branch_as_block` helper. The
  helper is also used for bare-statement `else` branches
  to ensure both arms of an if/else are braced. New
  module-level constant `_SHORT_CIRCUIT_STATEMENT_TYPES`
  enumerates the four qualifying statement types. New
  helper `_short_circuit_body(node)` returns the inner
  short-circuit statement for either Tier-1-input or
  Tier-2-input shapes (block-with-one-short-circuit). The
  Tier-1 width check ("would the single-line form exceed
  80 characters? → fall back to Tier 2") is NOT yet
  implemented; lands with the wrap-priority phase.
  Calibration-recon impact: PARTIAL dropped from 14 to 3
  (11 short-circuit fixtures unblocked); MATCH bumped
  from 21 to 34 of 83 fixtures.
- Phase 2p throws clauses on method declarations: new
  `_emit_throws` handler registered for the `throws` node;
  `_emit_method_declaration` updated to detect the optional
  throws child during its named-children scan and emit it
  between the signature line and the opening brace. Per
  the "Method and Constructor Declarations / Throws Clause"
  spec section: throws on its own line, single-indented
  (4 spaces from the method declaration). Single-line form
  only — the priority-2 "one per line, types left-aligned"
  multi-exception form lands with the wrap-priority phase.
  Calibration-recon impact: 11 previously-PARTIAL fixtures
  unlocked (`method_declaration with throws clause` was the
  single most common refusal); MATCH bumped from 16 to 21
  of 83 fixtures. The newly-emitting throws fixtures split
  between MATCH (5) and DIFFER (6, mostly due to the
  multi-exception wrapping rule).
- Phase 2o line + block comment emission: new
  `_emit_comment` handler registered for both
  `line_comment` and `block_comment` node types. Comments
  emit verbatim — single-line through `Emitter.write` and
  multi-line block comments (typical javadoc) through
  `Emitter.write_raw_lines`. When the source has the
  comment at the right column for the current
  `indent_level`, this produces correctly-indented output;
  misindented comments emit with the developer's original
  indent. Javadoc reflow (orphan-word reflow, `@tag`
  continuation alignment, inline-tag handling) per the
  "Javadoc Comments" spec section and side-comment
  attachment (end-of-line `// explanation`) are both
  deferred to subsequent phases. Phase-driven recon (Phase
  2o gate run) bumped MATCH from 12 to 16 of 83 existing
  fixtures and dropped MISSING from 31 to 12 — comments
  were the single biggest emitter gap in the fixture
  surface.
- Phase 2n annotations on declarations: refactored
  `_emit_modifiers` to handle both annotations and keyword
  modifiers per spec A3. Annotations emit on their own
  lines directly above the declaration (no blank between
  annotations or between the last annotation and the
  declaration); keyword modifiers continue to emit inline
  space-separated as before. New caller contract: the
  emitter writes its own trailing space (for keyword
  modifiers) or its own trailing newline + write_indent
  (for annotation-only modifiers), so the three callers
  (`_emit_class_declaration`, `_emit_field_declaration`,
  `_emit_method_declaration`) no longer write an
  intermediate `write(" ")` after the modifiers dispatch.
  New emitters: `_emit_marker_annotation` for `@Foo`,
  `_emit_annotation` for `@Foo(args)`,
  `_emit_annotation_argument_list` for the annotation
  argument list (comma-space-separated, single-line only
  — multi-line wrapping per spec A3's
  "Annotations with arguments" subsection lands with the
  wrap-priority phase), and `_emit_element_value_pair`
  for named-arg form `key = value`. After Phase 2n the
  formatter handles realistic annotation-bearing
  declarations like
  `@Override public String name() { return n; }` and
  `@Schedule(hour = "12") class A {}`.
- Phase 2m ternary, object creation, and generic types:
  `_emit_ternary_expression` emits Tier 1 (single-line)
  `COND ? CONSEQUENCE : ALTERNATIVE` with single space on
  each side of `?` and `:` per the "Whitespace and Operator
  Spacing" spec section. The multi-tier wrapping (Tiers 2,
  3, 4 per "Line Continuation / Ternary Operator") lands
  with the wrap-priority phase.
  `_emit_object_creation_expression` emits
  `new TYPE(ARGS)` with single space after `new`, no
  space before the argument list. Refuses anonymous class
  bodies (`new Type() { ... }`, Phase 2c8 scope) and
  explicit type-argument constructors
  (`new <T>Foo(...)`, later phase). `_emit_generic_type`
  emits `TYPE<TYPE_ARGS>` with no spaces;
  `_emit_type_arguments` emits `<TYPE, TYPE, ...>` or the
  diamond
  `<>` with comma-space separators per the spec.
  `scoped_type_identifier` (`Outer.Inner`) registered as
  `_emit_verbatim`. After Phase 2m the formatter handles
  realistic field declarations like
  `Map<String, Integer> m = new HashMap<>();` and
  `String s = x > 0 ? "pos" : "neg";`.
- Phase 2l throw / break / continue / labeled:
  `_emit_throw_statement` emits `throw EXPR;` with single
  space between keyword and expression.
  `_emit_break_statement` and `_emit_continue_statement`
  emit either bare `break;` / `continue;` or the labeled
  `break LABEL;` / `continue LABEL;` form with single
  space between keyword and label per the spec's
  "Labels and Labeled break/continue" section (C7).
  `_emit_labeled_statement` emits `LABEL:` on its own line
  and the labeled statement on the next line at the same
  indent per the same spec section.
- Phase 2k try/catch/finally with multi-catch:
  `_emit_try_statement` emits `try BODY` followed by zero-
  or-more cuddled catch clauses and an optional cuddled
  finally clause, per the "Closing Brace Rules" spec
  section's bullets for `catch` and `finally`.
  `_emit_catch_clause` emits `catch (PARAM) BODY` with the
  same-line-brace form. `_emit_catch_formal_parameter`
  emits `TYPE NAME` and refuses modifiers / annotations
  (those land with the annotation phase).
  `_emit_catch_type` handles multi-catch via space-space
  around `|` per the "Multi-catch" spec section's
  binary-operator-like spacing rule; single-line form only
  (the priority 2 / 3 two-line / one-per-line wrapping
  forms land with the wrap-priority phase).
  `_emit_finally_clause` emits `finally BODY`. After
  Phase 2k the formatter handles realistic try blocks:
  `try { x(); } catch (IOException | SQLException e) { handle(e); } finally { cleanup(); }`.
  Try-with-resources is a separate
  `try_with_resources_statement` node type in the grammar
  and refuses cleanly via the dispatcher; it lands with
  the resource-management phase.
- Phase 2j loop statements: `_emit_for_statement` (classic
  three-part header `for (init; cond; update) BODY` with
  single space after each non-empty header separator per the
  "Whitespace and Operator Spacing" spec section's
  "After semicolons in for headers" row; empty `for (;;)`
  case handled with no interior spaces).
  `_emit_enhanced_for_statement` covers the for-each form
  `for (TYPE NAME : VALUE) BODY` with single space on each
  side of `:`. `_emit_while_statement` emits
  `while (cond) BODY`. `_emit_do_statement` emits
  `do BODY while (cond);` with the cuddled `} while` per
  "Closing Brace Rules". All four use the same-line-brace
  control-flow form via the existing `_emit_block` emitter.
  After Phase 2j the formatter handles realistic loop-
  bearing methods like
  `for (int i = 0; i < n; i++) { use(i); }` and
  `for (String s : items) { print(s); }`. Refusals: all
  four loop emitters refuse brace-less bodies (those land
  with the short-circuit-conditionals phase); the classic
  for-statement also refuses comma-separated init or
  update expressions (`for (i = 0, j = 0; ...; i++, j++)`)
  since the grammar surfaces those as multiple children
  sharing the same field name and `child_by_field_name`
  would silently drop all but the first — multi-init /
  multi-update support lands with the wrap-priority phase.
- Phase 2i if/else control flow: `_emit_block` for the
  same-line-brace control-flow block shape (per the
  "Brace Placement / Same-Line Style" spec section);
  `_emit_if_statement` for `if (cond) { ... }`, cuddled
  `} else { ... }`, and recursive `else if` chains via the
  grammar's `alternative` field. Method-declaration bodies
  continue to be emitted inline by
  `_emit_method_declaration` (Allman form), which doesn't
  dispatch through the new `block` emitter. Refusals:
  brace-less Tier 1 short-circuit form
  (`if (x) return;`) — short-circuit handling lands in
  its own phase; multi-line condition wrapping (Allman
  `{` on its own line per the
  "Exception: Multi-Line Conditions" spec rule) — lands
  with wrap-priority logic. After Phase 2i the formatter
  handles realistic conditional code:
  `if (x == 1 && y != 2) { compute(); } else { other(); }`.
- Phase 2h statement emitters in method bodies:
  `_emit_method_declaration` extended to emit body statements
  with proper +4 indent and one-statement-per-line layout.
  New emitters: `_emit_return_statement` (handles both
  `return;` and `return EXPR;`), `_emit_expression_statement`
  (for assignment-as-statement, method-call statement, update
  statement), and `_emit_assignment_expression` (space-space
  around any assignment operator — `=`, `+=`, `-=`, `*=`,
  `/=`, `%=`, `&=`, `|=`, `^=`, `<<=`, `>>=`, `>>>=` — per
  the "Whitespace and Operator Spacing" spec section's
  assignment-operator row, with the operator text recovered
  from the `operator` field). `local_variable_declaration`
  shares the existing `_emit_field_declaration` emitter
  since the two have identical grammar shapes (modifiers +
  type + variable_declarator(s) + `;`). After Phase 2h the
  formatter accepts realistic method bodies like
  `int compute() { int r = a + b; return r; }`. Refusals:
  control-flow statements (`if`, `for`, `while`, `do`, `try`,
  `switch`) — each will land with its own phase carrying the
  same-line-brace and condition-wrapping rules from the spec's
  "Brace Placement / Same-Line Style" and per-construct
  sections. The legacy
  `test_method_with_body_not_yet_supported` test was removed
  (promoted to the new statement tests).
- Phase 2g method declarations with empty bodies:
  `_emit_method_declaration` emits the signature line in
  `[modifiers] TYPE NAME(formal_parameters)` shape and places
  the body braces in Allman style on their own lines per the
  "Brace Placement / Allman Style" spec section.
  `_emit_formal_parameters` emits comma-separated parameters
  on a single line (wrap-priority logic from the
  "Method and Constructor Declarations / Parameter Placement"
  spec section deferred). `_emit_formal_parameter` emits
  `TYPE NAME`. `_emit_array_type` emits `Type[]` for array
  parameter types (typical `String[] args` in main methods),
  stripping any developer-written interior whitespace per
  the spec's "Multi-dimensional arrays" subsection. The
  formatter now accepts inputs like
  `public class Main { public static void main(String[] args) {} }`
  and produces the expected Allman-braced multi-line output.
  Refusals: throws clauses (later phase — throws-clause
  wrapping), type parameters on methods (later phase —
  generic types), abstract / interface methods (later phase —
  interface bodies), parameter annotations (later phase —
  annotations), and method bodies containing statements
  (later phase — statement emitters). The legacy
  `test_method_declaration_not_yet_supported` test was
  removed (promoted to a positive `test_empty_method_body`
  assertion); `test_unknown_node_type_raises` was retargeted
  to use `return_statement` since `method_declaration` is now
  supported.
- Phase 2f single-line expression operations: `field_access`
  (no spaces around the dot), `instanceof_expression`
  (non-pattern form — single space on each side of the
  `instanceof` keyword), `cast_expression` (single space
  after the closing cast paren per the spec's
  "Cast expressions" subsection), `method_invocation`
  (single-line form only — wrap-priority logic from the
  "Method Call Arguments" spec section is deferred to a
  later phase), and `argument_list` (comma-space-separated
  arguments, single-line form only). The pattern-binding
  form of instanceof (`obj instanceof Type t`) refuses
  with `NotImplementedError`; it lands with the pattern-
  matching emitters. Method invocations with explicit type
  arguments (`obj.<Type>method(...)`) also refuse; they
  land with the generic-type emitters. The single-line
  argument-list form does NOT yet honor the four-priority
  wrapping rules; calls whose single-line emission exceeds
  80 chars currently emit as-is (no warn) — the
  width-measurement + Pn → Pn+1 promotion logic from the
  spec's "Method Call Arguments" section lands in a later
  phase.
- `tooling/scripts/requirements.txt` — runtime dependency pins
  for the formatter: `tree-sitter==0.25.2` and
  `tree-sitter-java==0.23.5`. Python 3.10+ required.
- `tooling/scripts/tests/test_format_java.py` — smoke tests for
  the Phase 2a scaffolding (15 tests), extended in Phase 2b with
  Emitter and leaf-dispatch tests, and in Phase 2c with
  format_source-end-to-end tests, idempotency tests, and
  unsupported-construct rejection tests, (Phase 2d)
  modifier-emission tests including modifier-order preservation
  and annotation refusal, and (Phase 2e) expression-form
  initializer tests covering arithmetic / comparison / boolean /
  shift / bitwise binary operators, unary `-` / `!` / `~`,
  pre- and post-increment, parenthesization, and ternary
  refusal, and (Phase 2f) single-line expression-operation
  tests covering field access, method calls (with / without
  receiver, with / without arguments, with compound
  arguments), cast expressions, non-pattern instanceof, and
  refusals for the pattern-binding instanceof, record-pattern
  instanceof, explicit-type-witness method call, and
  intersection-type cast forms, and (Phase 2g) method-
  declaration tests covering empty body, modifiers,
  parameter list (zero, one, multiple, array-typed), packed
  field+method members, and refusals for the body-with-
  statements (lifted in Phase 2h), throws, type-parameter,
  and abstract-method forms, and (Phase 2h) statement-emitter
  tests covering return-with-value, return-without-value,
  return-with-expression, expression-statement (method call,
  assignment), compound assignment operators (`+=` / `*=`),
  local variable declarations (single, multiple, with
  modifier), the if-statement-not-yet-registered (now
  lifted; retargeted to for-statement) dispatcher fail-mode,
  (Phase 2i) if/else tests covering simple if-with-block,
  if-else, else-if chain, compound boolean condition, empty
  consequence block, and the brace-less Tier 1 refusal, and
  (Phase 2j) loop tests covering classic for with LVD init,
  bare-expression init, empty `for (;;)`, while loop,
  do-while with cuddled `} while (cond);`, enhanced-for
  with primitive type, enhanced-for with named type, and
  refusals for multi-init and multi-update comma-separated
  forms, and (Phase 2k) try/catch/finally tests covering
  try-catch, try-finally, multi-catch-with-finally (all
  clauses cuddled), `|`-separator spacing in multi-catch,
  and the try-with-resources refusal, and (Phase 2l)
  throw/break/continue/labeled tests covering bare throw,
  unlabeled break, unlabeled continue, labeled break with
  the label on its own line, and labeled continue, and
  (Phase 2m) ternary + object-creation tests covering simple
  ternary, ternary with compound condition, object creation
  with no args / with args / with diamond generic / with
  comma-separated type args / with scoped type, plus the
  anonymous-class-body refusal, and (Phase 2n) annotation
  tests covering marker annotation on class, annotation
  with string arg, annotation with element_value_pair
  (named arg form), annotation + keyword modifiers,
  multiple annotations on class, annotation on method,
  multiple annotations on method, annotation on field, and
  annotation-only-no-keyword form, and (Phase 2o) comment
  tests covering single-line block comment above a field /
  above a method, line comment inside a method body, and
  multi-line block comment with interior indent preserved,
  (Phase 2p) throws-clause tests covering single
  exception, multi-exception single-line, and modifiers +
  throws + body combinations, and (Phase 2q) short-circuit
  Tier 1 tests covering braceless-non-short-circuit
  wrapping, braceless-short-circuit-stays-Tier-1,
  braced-short-circuit-collapses-to-Tier-1, and
  if/else-inhibits-Tier-1, and (Phase 2r) constructor +
  static-initializer tests covering no-args constructor,
  args + body, throws, Allman static initializer with
  one statement, and static initializer with multiple
  statements, and (Phase 2s) interface tests covering
  empty interface, interface with abstract method,
  interface with constant + method, interface with
  default method, and interface with abstract method +
  throws clause, and (Phase 2t) type-use annotation tests
  covering single annotated_type in throws and multi
  annotated_types in throws, and (Phase 2u) wildcard +
  enum tests covering unbounded wildcard, extends-bound
  wildcard, super-bound wildcard, simple enum constants,
  enum constants with arguments, and enum with
  constructor + field after constants, and (Phase 2v)
  lambda tests covering zero args, single inferred-type
  param, multi inferred-type params, explicit-typed
  param, and lambda with block body (185 tests total).

### Changed

- `tooling/scripts/tests/requirements.txt` — now pulls in the
  runtime requirements via `-r ../requirements.txt` so the
  formatter under test has its `tree-sitter` /
  `tree-sitter-java` imports available.
- `.github/workflows/pytest.yaml` — added Python 3.14 to the
  CI matrix alongside 3.10–3.13.
- `.github/dependabot.yml` — added `pip` ecosystem coverage for
  `/tooling/scripts` and `/tooling/scripts/tests` with the
  standard 21-day cooldown so the new `tree-sitter` and
  `tree-sitter-java` pins receive routine update PRs through
  the same gate as the existing Maven and GitHub Actions
  ecosystems.
- `docs/java-coding-standards.md` — substantially expanded and
  rewritten in preparation for the 0.3.0 architectural shift to
  the pure-Python AST-based formatter. The document now covers
  all 25 spec sections (A1–A5 introductory, B1–B12 modern-syntax
  constructs, C1–C8 cross-cutting clarifications), promotes the
  Indentation section to a top-level rule, adds the explicit
  "4 spaces, no tab characters" directive, adds a Trailing
  Whitespace / End-of-File Newline section, and revises the
  Tooling section to describe `tooling/scripts/format_java.py`
  (the upcoming tree-sitter-java AST formatter) as the canonical
  emitter invoked via the `format_file.py` thin wrapper. The
  legacy "Claude Prompt for Java Formatting" section and the
  per-script "Scripted Formatting Notes" section are removed —
  they described the JDT-pipeline-plus-six-override-scripts
  architecture that 0.3.0 supersedes.

## [0.2.8] - 2026-05-05

**Note:** Net-pipeline summary line + mtime preservation on
net-zero runs. Supersedes the JDT-only summary line shipped in
0.2.7 — that line was technically accurate but cosmetically
misleading: JDT re-serializes its output even when no formatting
decisions changed, so the summary reported "JDT modified N
files" on every run even when the override scripts undid all of
JDT's byte-level edits and `git diff` was clean.

The 0.2.8 fix snapshots every target's content + atime + mtime
before the pipeline starts, runs JDT and the six override scripts
(unchanged behavior), then compares each file's final content to
the pre-pipeline snapshot. Two consequences:

- The summary line now reports the **net** modified count
  (`Pipeline: <N> files processed, <M> modified.`), so a fully
  spec-compliant codebase reports `0 modified` and matches what
  `git diff` shows.

- Files whose final content is bit-identical to the input have
  their original mtime restored via `os.utime()`. JDT's
  out-of-band write no longer churns IDE reloads, Maven/Gradle
  build caches, or `make`-style timestamp tracking on net-zero
  runs.

### Fixed

`tooling/scripts/format_file.py`:

- Replaced the `_file_signature` helper (which returned a
  size+hash 2-tuple) with `_file_snapshot`, which also captures
  the file's atime and mtime in nanoseconds. The two extra
  fields support the new mtime restore. `FileNotFoundError` is
  the only exception caught; `PermissionError` and other
  `OSError` subclasses propagate intentionally — a permission
  flip mid-pass is a genuine anomaly that should fail loud
  rather than silently count as "modified" in the summary.

- New `_restore_mtime(path, atime_ns, mtime_ns)` helper. Wraps
  `os.utime()` in a broad `try`/`except OSError` and prints a
  one-line `WARNING: could not restore mtime on <path>: <exc>`
  to stderr on any failure. The mtime restore is purely
  cosmetic and must never abort the pipeline.

- `main()` restructured into three explicit stages. Stage 1
  takes a pre-pipeline snapshot of every target. Stage 2 runs
  the JDT pass and the six override scripts (unchanged
  behavior). Stage 3 takes a post-pipeline snapshot, prints the
  net summary, and restores mtimes on bit-identical files. The
  `JDT pass: ...` line from 0.2.7 is replaced by
  `Pipeline: ...`. The summary prints unconditionally when the
  target list is non-empty, including when JDT or an override
  script exited non-zero. The Stage 3 comparison loop catches
  `OSError` per-file, so one unreadable file emits
  `WARNING: could not re-snapshot <path>: <exc>` and is counted
  as modified, rather than crashing the whole orchestrator.

### Tests

- `tooling/scripts/tests/test_format_file.py` — five tests
  renamed `test_jdt_summary_*` -> `test_pipeline_summary_*` and
  their assertions updated from `JDT pass:` to `Pipeline:`. One
  test renamed `test_file_signature_returns_none_for_missing`
  -> `test_file_snapshot_returns_none_for_missing` to track the
  helper rename.

- Three new tests:
  - `test_pipeline_preserves_mtime_when_net_zero` pins a target's
    mtime to a known past value, runs the pipeline against a
    spec-compliant input, and asserts the mtime is unchanged
    after the run.

  - `test_pipeline_advances_mtime_when_modified` does the same
    pin, but with non-compliant input the pipeline rewrites,
    and asserts the mtime DID advance — confirming the restore
    is contingent on byte-content equality, not unconditional.

  - `test_restore_mtime_warns_on_oserror` calls `_restore_mtime`
    on a non-existent path and asserts the helper emits a
    `WARNING` to stderr without raising.

- Total test count: 288 -> 291 (three new tests; no fixture
  changes).

### Migration

Adopting projects pinned to `v0.2.7` should:

1. Bump the submodule pin to `v0.2.8`.

2. The `JDT pass: ...` line that 0.2.7 emitted is replaced by
   a `Pipeline: ...` line of the same shape. Any downstream
   tooling that grepped for `JDT pass:` needs to grep for
   `Pipeline:` instead.

3. On idempotent runs (codebases already in spec-compliant
   shape), the `M modified` count drops to 0 and target file
   mtimes are preserved. IDE / build-cache churn from
   `format_file.py` invocations should disappear in steady
   state.

## [0.2.7] - 2026-05-05

**Note:** Observability fix. The orchestrator now prints a JDT-pass
summary line so users can see how many files were rewritten by the
JDT stage. Previously, a `format_file.py` run that ended with six
"modified 0" rows from the override scripts could hide the fact
that JDT had just rewritten dozens of files in the same pass. No
behavior change to formatting itself; pure reporting.

Surfaced during 0.2.6 adoption in `sz-sdk-java`: an 82-file JDT
rewrite (the wrong-shape `throws`-clause delta) was invisible in
the orchestrator's stdout because none of the Python override
scripts touched those files (JDT had already shaped them
correctly). The user verified the rewrite via `git diff`, but the
orchestrator's own output gave no hint.

### Fixed

- `tooling/scripts/format_file.py` — added a JDT-pass summary line
  emitted between the JDT subprocess and the first override
  script. Format:

  ```
  JDT pass: <N> files processed, <M> modified.
  ```

  Implementation: snapshot `(size, sha256)` for every target file
  before the JDT subprocess runs; recompute after; count entries
  whose pre/post signatures differ. Hashing reuses the existing
  `_sha256(path)` helper (streams in 1 MiB chunks), so memory
  stays bounded on bulk passes over thousands of files. Cost is
  rounding-error compared to JVM startup for the JDT subprocess
  (typical Java sources are KB-scale; a 5,000-file bulk pass
  adds well under a second of disk I/O on SSD).

  The new helper `_file_signature(path)` returns
  `(size, sha256-hex)` for an existing file, or `None` for a
  missing one (so a stat-after-delete doesn't raise; a deleted
  file's `None` compares unequal to its prior signature, which
  correctly counts it as "modified" without a special case at
  the call site).

  The summary line prints unconditionally when the path list is
  non-empty, including when the JDT pass exited non-zero — the
  modified count up to the failure point is more informative than
  silence.

### Changed

- Every shared FAQ under `docs/faqs/` now starts with an H1
  heading (`#`) instead of H2 (`##`), with the rest of each
  file's heading hierarchy shifted up one level to match. The
  H2-as-title convention had accumulated across all five FAQs
  and was flagged in PR review as a CommonMark / GitHub-renderer
  structural error (a document with no H1 is treated as
  title-less by many tools). Sweep covers
  `conventions/adding-new-faqs.md`,
  `conventions/cspell-word-list-policy.md`,
  `building/java-formatting-standards.md`,
  `building/javadoc-reflow-conventions.md`, and
  `testing/system-stubs-and-output-capture.md`. No content
  changes; only heading levels.

### Tests

- `tooling/scripts/tests/test_format_file.py::test_jdt_summary_*`
  — five new unit tests covering: summary line is emitted on a
  successful single-file pass, the count is 0 when no JDT change
  is needed (already-formatted input), `_file_signature` returns
  `None` for a missing file, the summary line is still emitted
  when the JDT subprocess exits non-zero (so a partial-failure
  run is observable in stdout), and the summary line is skipped
  when the resolved target list is empty (so a `--help` passthrough
  doesn't emit a confusing "processed 0, modified 0" line).
- Total test count: 283 → 288 (five new unit tests; no fixture
  changes).

### Migration

No migration needed. Adopting projects pinned to `v0.2.6` should:

1. Bump the submodule pin to `v0.2.7`.
2. Re-run `format_file.py` from the project root or as part of
   normal use; expect one new line of output per invocation that
   resolves to a non-empty target list
   (`JDT pass: <N> files processed, <M> modified.`). Invocations
   that resolve to an empty target list (e.g. `--help`
   passthrough) are unchanged. No diff to source files
   attributable to this change — the summary line is purely
   cosmetic.

## [0.2.6] - 2026-05-05

**Note:** Two-part fix to the multi-exception `throws`-clause
shape produced by the orchestrator. The 0.2.5 JDT profile
force-split every multi-exception clause onto multiple lines
(even when the assembled clause fit within 80 chars) and
indented continuations under `throws` instead of
column-aligning them with the first exception. The spec example
at `docs/java-coding-standards.md` lines 198-213 prescribes
neither shape: stay on one line if the clause fits; otherwise
wrap with each subsequent exception column-aligned under the
first.

The fix has two pieces because JDT alone cannot produce the
spec layout. The JDT alignment value flip eliminates the
premature wrap (Bug 1) and gets `throws` onto its own line.
A new post-JDT override script — `fix_throws_alignment.py` —
then reformats the wrap continuations so they column-align
with the first exception (Bug 2). Together they produce the
spec example output byte-for-byte for both same-line and
column-aligned-wrap cases.

### Fixed

- `tooling/ide/java-formatter.xml` — flipped two settings:
  - `alignment_for_throws_clause_in_method_declaration`: 21 → 33.
  - `alignment_for_throws_clause_in_constructor_declaration`: 21 → 33.

  Bit decomposition of value 33: `M_INDENT_ON_COLUMN (32)` +
  `M_COMPACT_SPLIT (1)`. Pre-0.2.6 was 21 (`M_FORCE (16)` +
  `M_NEXT_PER_LINE_SPLIT (5)` = always wrap to next line, then
  one exception per line). The new value places `throws` on its
  own line (single-indent past the method declaration, per the
  spec) and packs as many exceptions as fit within 80 chars on
  the same line as `throws`. JDT alone, however, cannot
  column-align continuations when wrapping is needed — that's
  what the new script handles.

- `tooling/scripts/fix_throws_alignment.py` — **new** override
  script in the orchestrator pipeline (Tier 6, runs last). For
  any method or constructor `throws` clause it finds, the script
  collects all exception types across single- or multi-line
  inputs, then re-emits the clause in spec layout:
  - Same-line if the assembled clause fits within 80 chars.
  - Otherwise, each subsequent exception on its own continuation
    line, with leading whitespace = method indent + 4 (single
    indent for `throws`) + `len("throws ")` so the first
    character of every exception lands directly under the first
    exception of the `throws` line.

  The script is idempotent (running twice produces the same
  output as running once), defensive (skips any line whose body
  contains a brace `{` or `}`, which is the only structural
  punctuation that cannot legitimately appear inside a clean
  `throws` clause; parens are allowed because they show up in
  annotation argument lists like `@MyAnno(level=ERROR)` and a
  paren-aware comma splitter handles those), and tolerant of
  qualified type names (`java.io.IOException`).

- `tooling/scripts/format_file.py` — added
  `fix_throws_alignment.py` to `SCRIPT_ORDER` after
  `fix_need_braces.py`. Pipeline now runs six override scripts
  after JDT instead of five. Top-of-file docstring updated to
  describe the new Tier 6 step.

### Tests

- `tooling/scripts/tests/fixtures/throws_alignment/` — thirteen
  new fixtures exercising the new script in isolation: single-
  exception class method, single-exception interface, multi-
  exception fits, multi-exception wraps with column alignment,
  compact-packed input re-aligns, qualified type names, already-
  correct idempotency, single-exception under-80 (idempotent),
  single-exception genuinely-over-80 (kept as-is), leading
  annotations on exception types preserved, generic type
  parameters as throws types, constructor throws wraps column-
  aligned, and annotation arguments containing commas
  (`@MyAnno(a=1, b=2)`) — the last guards the paren-aware
  splitter against fragmenting the exception list on inner
  commas. All use generic `Foo` / `AlphaException` /
  `BetaException` / `GammaException` /
  `AReallyLongExceptionTypeName*` /
  `AnUnreasonablyLongExceptionTypeName*` /
  `AnAbsurdlyLongExceptionTypeName*` placeholders — no Senzing
  or SDK identifiers anywhere.
- `tooling/scripts/tests/fixtures/orchestrator/12_throws_clause_multi_exception_fits_one_line`
  — locks in Bug 1 fix end-to-end (three exceptions totaling
  under 80 chars; expected output keeps them on the same line
  as `throws`).
- `tooling/scripts/tests/fixtures/orchestrator/13_throws_clause_multi_exception_wraps_column_aligned`
  — locks in the post-JDT script's column-aligned wrap
  end-to-end (three deliberately-long exception names; expected
  output places the first on the `throws` line, continuations
  paren-aligned under it).
- `tooling/scripts/tests/test_format_file.py::test_canonical_script_order`
  — extended to assert the new six-script pipeline order.
- Total test count: 264 → 282. Breakdown of the +18: 13 new
  fixture cases under `throws_alignment/` × 1 parametrized test
  each = 13; 1 new unit test (`test_returns_tuple`) = 1; 2 new
  orchestrator fixtures under `orchestrator/` × 2 parametrized
  tests each (`test_pipeline_produces_expected_output` and
  `test_pipeline_idempotent`) = 4. The
  `test_canonical_script_order` assertion was extended in place
  (existing test, no count delta).

### Migration

Adopting projects pinned to `v0.2.5` should:

1. Bump the submodule pin to `v0.2.6`.
2. Re-run
   `python3 .java-coding-standards/tooling/scripts/format_file.py`
   from the project root. Expect a small targeted diff at every
   multi-exception `throws` site that was previously force-split
   by 0.2.5; those clauses should re-flow back onto a single
   line (when they fit) or column-align under the first
   exception (when they need to wrap). The bulk count varies by
   project — adoption of 0.2.5 typically left dozens-to-hundreds
   of such sites in a wrong-shape state per consumer codebase.
3. Re-run `mvn -Pcheckstyle validate` from the project root.
   The 0.2.5 wrong-shape clauses didn't fail checkstyle (the
   spec rule has no checkstyle module), so this is mostly a
   readability-and-spec-compliance follow-up.

## [0.2.5] - 2026-05-04

**Note:** Two fixes in this release.

1. **SessionStart hook redesign.** The 0.2.4 attempt at fixing
   the freshness-nudge visibility (redirect `echo` to stderr)
   does not actually work in practice. Empirically verified end-
   to-end against the live origin: Claude Code does not surface
   stderr from `SessionStart` hooks to the user's terminal
   because `SessionStart` is a **non-blocking** hook event — for
   non-blocking events, only stdout reaches the model (as
   captured context) and stderr is dropped from a user-
   visibility standpoint. There is no documented user-visible-
   message channel for `SessionStart` direct-to-terminal at all.

   0.2.5 replaces the broken stderr approach with a stdout-based
   relay-instruction wrapper that the model surfaces to the user
   reliably. The hook also switches the comparison target from
   "behind upstream/main" to "behind latest released tag" via
   `git ls-remote --tags origin`, which (a) eliminates the side
   effect that the prior hook had on the local submodule clone
   (the previous template did `git fetch origin main`, which
   advances the local `origin/main` ref every session start) and
   (b) stops nudging on unreleased commits sitting on `main`.

2. **Javadoc reflow off-by-one.** `fix_javadoc_tags.py` had a
   fast-path for single-line `@param` / `@return` / `@throws`
   inputs that emitted them unchanged regardless of length. When
   the JDT pass re-indented a tag line that fit at the old indent
   but no longer does at the new one (typical when a 2-space-
   indented codebase gets converted to 4-space indent), the
   single-line input could land at 81+ chars and the fast-path
   pass-through left it on disk. The fix closes the off-by-one
   so single-line tag inputs that exceed 80 chars after JDT
   re-indentation now reflow correctly under the 80-char ceiling.

### Fixed

- `adoption/claude-md-templates/claude-hooks-snippet.json` —
  replaced the SessionStart hook command. New command:
  - Uses `git ls-remote --tags origin` (read-only against origin)
    instead of `git fetch -q origin main` (mutates the local
    clone). Eliminates the per-session-start advance of the local
    `refs/remotes/origin/main` ref.
  - Compares the local pin against the latest released tag
    (highest `sort -V`) at origin, not against `main` HEAD.
    Stops nudging on unreleased commits.
  - Resolves both "latest tag's commit SHA" and "current
    commit's tag name (if any)" from the same `ls-remote`
    output by matching `git rev-parse HEAD` against the
    remote's tag→SHA table, with `^{}` suffixes stripped.
    Importantly, this works on submodule clones whose local
    refspec does not fetch tags (the default) —
    `git tag --points-at HEAD` would have returned empty in
    that common case, producing a false "current pin is
    untagged" nudge even when HEAD was at the latest released
    tag.
    The SHA-against-remote-table approach is robust to any
    local tag state.
  - Filters out dereferenced annotated-tag refs
    (`refs/tags/X^{}`) that `ls-remote` emits alongside the
    primary refs, via `grep -v "\^{}$"`.
  - Sanitizes the resolved `$latest` and `$current` tag names —
    rejects (silently exits) if either contains characters
    outside `[A-Za-z0-9._-]`. Defends against an attacker with
    origin write access pushing a tag whose name contains
    crafted text that would otherwise be rendered verbatim
    into the model-relay message. Pure semver tags pass
    through unchanged. Low-severity in practice (requires
    repo write access) but the defense is cheap.
  - When the local pin is out of date, emits an explicit relay
    instruction to **stdout** beginning with
    `INSTRUCTION FOR ASSISTANT (from SessionStart hook): ...`
    that directs the model to surface a verbatim "Heads up:"
    message to the user at the start of its first response.
    Claude Code captures stdout from SessionStart hooks as
    model context, so this is the documented user-visibility
    channel that actually works for SessionStart.
  - Each step uses `... || exit 0` to fall through silently on
    failure (network down, submodule missing, no tags, etc.).
  - The `_comment` block at the top of the snippet was rewritten
    to document the new design and explain why stderr / `exit 2`
    were tried in 0.2.4 and don't work.

- `adoption/adopt-standards-prompt.md` Step 5 — rewrote the
  SessionStart sub-step to describe the new model-relay-via-
  stdout mechanism, the tag-based comparison target, and why
  direct-to-terminal channels don't work for `SessionStart` in
  Claude Code. Updated the migration sub-step to detect any
  pre-0.2.5 hook by checking for any one of three git-plumbing
  substrings: `git fetch -q origin main` (the legacy 0.2.0–0.2.4
  read-write fetch), `git rev-list --count HEAD..origin/main`
  (the legacy 0.2.0–0.2.4 upstream comparison), or
  `git tag --points-at HEAD` (a draft-0.2.5 intermediate that
  used local-tag lookup, broken on fresh submodule clones —
  see the SHA-against-`ls-remote`-table fix above). All three
  are eliminated in the final 0.2.5 hook, so any match flags
  the hook for replacement. The path anchor
  `.java-coding-standards` is also required to avoid
  false-positive matches on user-customized hooks for unrelated
  submodules.

- `tooling/scripts/fix_javadoc_tags.py` — fixed the fast-path
  for single-line `@tag` inputs. The script now checks whether
  the reconstructed single-line output exceeds `MAX_LINE` (80);
  if so, it falls through to the multi-word wrap logic instead
  of emitting unchanged. The reflow logic itself was already
  correct (uses `<= max_content` for boundary acceptance); the
  fast path just bypassed it. Added an inline comment
  explaining the failure mode the new check guards against.

### Tests

- `tooling/scripts/tests/fixtures/javadoc_tags/07_single_line_param_overshoots_eighty`
  — new fixture reproducing the bug: a single-line `@param`
  input at 81 chars. Expected output wraps the description with
  the continuation aligned at the description-start column,
  matching the multi-line shape `fix_javadoc_tags.py` produces
  for already-wrapped `@param` blocks.
- Total test count: 261 → 264 (one new fixture × per-script +
  per-script-idempotency + cross-script-idempotency = 3 tests).

### Migration

Adopting projects pinned to `v0.2.0`–`v0.2.4` should:

1. Bump the submodule pin to `v0.2.5`.
2. **For the SessionStart hook**, update the command in
   `.claude/settings.json`. Two paths:
   - **Re-run `/init-java`** (recommended). The 0.2.5 adoption
     prompt detects any pre-0.2.5 hook (matching any one of
     `git fetch -q origin main`,
     `git rev-list --count HEAD..origin/main`, or
     `git tag --points-at HEAD`) and offers a one-step
     replacement, preserving any other SessionStart entries.
   - **Hand-patch.** Replace the `command` string in the
     `SessionStart` hook with the value from the 0.2.5
     `claude-hooks-snippet.json` template.
3. **For the javadoc reflow fix**, re-run
   `python3 .java-coding-standards/tooling/scripts/format_file.py`
   from the project root. Expect a small targeted diff at sites
   where a single-line `@param` / `@return` / `@throws` input
   exceeded 80 chars after JDT re-indentation; those lines now
   wrap correctly. No diff at sites that were already
   well-wrapped or under 80 chars.
4. Re-run `mvn -Pcheckstyle validate` from the project root.
   Any remaining `LineLength` violations in javadoc tag
   descriptions should clear; if any remain, they are
   source-side issues unrelated to this fix.

To verify the SessionStart fix end-to-end, with the submodule
artificially one tag behind the latest origin tag:

```bash
cd .java-coding-standards
git fetch --tags origin -q   # populate local tag refs (submodule
                             # clones don't have them by default)
git reset --hard <previous-tag> -q
cd ..
claude --continue
```

The model should surface a verbatim message in its first
response: `Heads up: .java-coding-standards has a newer release
available (X.Y.Z); current pin is X.Y.W. Run /init-java to
refresh.` (where X.Y.Z is the latest released tag and X.Y.W is
the previously-pinned tag, or `untagged` if HEAD points at an
unreleased commit).

## [0.2.4] - 2026-05-04

**Note:** Two fixes in this release:

1. **SessionStart hook visibility.** The `SessionStart` hook
   shipped in `adoption/claude-md-templates/claude-hooks-snippet.json`
   since 0.2.0 has been writing its "submodule is behind upstream"
   nudge to stdout. Per the Claude Code hooks documentation,
   stdout from a `SessionStart` hook is captured as additional
   context for the model and is **not** shown to the user;
   stderr is what appears in the user's terminal banner at
   session start. Result: the freshness-nudge integration
   described in the adoption prompt has been **non-functional
   from the user's perspective** in every consumer project that
   ran `/init-java` against 0.2.0–0.2.3 — the hook fired, the
   model saw the message, the user (the intended audience) saw
   nothing.

2. **Remaining JDT LineLength regressions.** 0.2.3 fixed the
   first-wrap over-indent on string-concat-in-method-call
   patterns. A separate, longstanding JDT issue produced **52
   `LineLength` violations** of three other shapes: assignments
   to long string literals, class declarations with long
   generic-parameter lists, and variable declarations with long
   generic types. Each shape had a relevant
   `org.eclipse.jdt.core.formatter.alignment_for_*` key set to
   `0` (NO_ALIGNMENT — never wrap), so JDT joined the
   pre-formatted source onto a single over-80 line at every
   site. Plus `wrap_before_assignment_operator` was `false`,
   which would put `=` at the end of the previous line on a
   wrap rather than starting the continuation line per the
   spec's "operator starts the continuation line" rule.

### Fixed

- `adoption/claude-md-templates/claude-hooks-snippet.json` — the
  `SessionStart` hook's `echo` is now redirected to stderr
  (`>&2`) so the nudge surfaces in the user's terminal at
  session start. The `_comment` block at the top of the snippet
  was extended to document the stdout/stderr distinction so
  future maintainers don't regress the fix.
- `adoption/adopt-standards-prompt.md` Step 5 (hooks merge) —
  added a `### Migration` sub-step that scans an existing
  `.claude/settings.json` for the buggy 0.2.0–0.2.3 SessionStart
  command (matches "NOTE: .java-coding-standards is " without
  the stderr redirect) and offers to replace it via
  `AskUserQuestion`. Catches every consumer project on its next
  `/init-java` refresh without requiring users to know the bug
  existed. The accompanying SessionStart explanation now
  documents why the redirect is load-bearing.
- `tooling/ide/java-formatter.xml` — flipped four JDT keys to
  let the formatter wrap long declarations at split points the
  spec already permits:
  - `alignment_for_assignment` 0 → 16: JDT will now wrap at the
    `=` operator when an assignment exceeds 80 chars (covers
    `static final String FOO = "long literal";` and
    `Map<...> name = new ...<>();`).
  - `alignment_for_type_parameters` 0 → 16: JDT will wrap inside
    a class's `<...>` declaration when the type-parameter list
    pushes the line past 80 chars.
  - `alignment_for_type_arguments` 0 → 16: same for
    type-argument lists on method calls and generic instantiations.
  - `wrap_before_assignment_operator` false → true: when the
    `=` wrap fires, the `=` starts the continuation line per
    the spec's "operator starts the continuation line" rule.

  Value 16 = M_FORCE (no other flags), which combined with
  `continuation_indentation=1` (from 0.2.3) produces a +4
  per-level wrap — matching the spec's continuation indent.

### Tests

- `tooling/scripts/tests/fixtures/orchestrator/09_long_assignment_wraps_at_eq`
  — generic `static final String NAME = "long path...";` that
  exceeds 80 chars; expected output wraps at `=` with `=`
  starting the continuation line.
- `tooling/scripts/tests/fixtures/orchestrator/10_long_generic_class_decl_wraps`
  — generic class declaration with `<E extends ..., B extends ...>`
  that exceeds 80; expected output wraps inside the angle
  brackets at the comma between type parameters.
- `tooling/scripts/tests/fixtures/orchestrator/11_long_generic_var_decl_wraps_at_eq`
  — generic local variable declaration with nested generics
  that exceeds 80; expected output wraps at `=`.
- Total test count: 255 → 261 (three new fixtures × two
  pipeline-test variants).

### Migration

Adopting projects pinned to `v0.2.0`–`v0.2.3` should:

1. Bump the submodule pin to `v0.2.4`.
2. **For the SessionStart hook**, update the command in
   `.claude/settings.json`. Two paths:
   - **Re-run `/init-java`** (recommended). The 0.2.4 adoption
     prompt detects the missing `>&2` and offers to fix it in
     place, preserving any other SessionStart entries.
   - **Hand-patch.** In `.claude/settings.json`, locate the
     SessionStart hook's `command` string and append `>&2`
     immediately after the closing quote of the `echo`
     argument (just before `|| true`):

     ```diff
     - && echo "NOTE: ... refresh." || true
     + && echo "NOTE: ... refresh." >&2 || true
     ```

3. **For the JDT LineLength fix**, re-run
   `python3 .java-coding-standards/tooling/scripts/format_file.py`
   from the project root. Expect a small targeted diff at each
   long-declaration site (assignments, generic class
   declarations, generic variable declarations). The diff
   should be review-friendly compared to 0.2.3's wider
   continuation-indent reflow.
4. Re-run `mvn -Pcheckstyle validate` from the project root.
   `LineLength` violations from these three categories should
   clear; any remaining violations (e.g., long string literals
   inside `// CSOFF: LineLength` blocks, or items already
   exempted by the `static final.*<.*>` ignore pattern) are
   pre-existing and unaffected.

To verify the SessionStart fix end-to-end, quit and resume
Claude Code with the submodule artificially one commit behind
upstream:

```bash
cd .java-coding-standards
git reset --hard HEAD~1
cd ..
claude --continue
```

The nudge
`NOTE: .java-coding-standards is 1 commits behind upstream/main. Run /init-java to refresh.`
should appear in the terminal banner before the input prompt.

## [0.2.3] - 2026-05-04

**Note:** Third orchestrator-regression fix in the 0.2.x series.
0.2.2 closed the `} catch / else / finally` and Tier 1 collapse
bugs but left a per-wrap-level over-indent: every JDT line wrap
added +8 of indent rather than the documented +4 per wrap level.
For shallow wraps the over-indent was cosmetic (cumulating to +8
from base instead of the documented +4); for nested wraps it
cumulated to +16 on double-wraps and +24 on triple-wraps, where
the documented cumulative effect is +8 and +12 respectively. The
overshoot pushed wrapped lines in string-concat-in-method-call
patterns past the 80-character limit. 0.2.3 corrects the per-wrap
indent so JDT output matches the spec example in
`docs/java-coding-standards.md` byte-for-byte:

```java
    throw new IllegalArgumentException(
        "Cannot specify a secondary value when "
            + "the primary value is null.  primary=[ "
            + primary + " ], secondary=[ "
            + secondary + " ]");
```

— first wrapped argument at single-indent (+4) past the
statement base; each subsequent operator continuation at
single-indent past the previous wrap (cumulating to +8 past
the statement base, matching the "8 spaces from base" wording
in the rule statement).

### Fixed

- `tooling/ide/java-formatter.xml` line 34 — flipped
  `continuation_indentation` from `2` to `1`. JDT applies this
  setting per wrap level, not cumulatively across wraps. With
  `2` (= 2 × indentation_size = 8 spaces), the first wrap
  landed at +8 from base and each subsequent wrap added another
  +8, producing the +16 / +24 / ... cascade the regression
  report cataloged. With `1` (= 1 × indentation_size = 4 spaces)
  per wrap level, the cumulative indent matches the spec
  example: first wrap +4, subsequent wraps +4 from each
  previous wrap (so +8 from base for double-wraps, +12 for
  triple, etc.).

  This release also reframes a long-standing wording ambiguity
  in the standards doc. Pre-0.2.3, the "General Continuation
  Indentation" section read "Continuation lines use 8 spaces
  (double indent) from the base indentation of the statement"
  — that wording described the cumulative effect for second-
  and-deeper wraps; the first wrap is single-indent (+4 from
  base), as the spec example shows. The same release rewrites
  that section and the four short-form summaries elsewhere in
  the docs to make the per-level vs cumulative distinction
  explicit. The `continuation_indentation` JDT setting is the
  per-level value (now `1`); the cumulative effect is what the
  rule describes.

### Tests

- `tooling/scripts/tests/fixtures/orchestrator/08_string_concat_spec_layout`
  — new end-to-end fixture that reproduces the spec example
  layout byte-for-byte. Locks in the fix and forestalls future
  regressions.
- `tooling/scripts/tests/fixtures/orchestrator/01_user_failure_cases/expected.java`
  and `03_long_line_wrapping/expected.java` — updated. Both
  fixtures previously locked in the buggy double-indent JDT
  output; the new expected files match the spec-aligned
  single-indent layout. No other fixtures changed.
- Total test count: 253 → 255 (one new fixture × two pipeline
  test variants).

### Migration

Adopting projects pinned to `v0.2.2` should:

1. Bump the submodule pin to `v0.2.3`.
2. Re-run `python3 .java-coding-standards/tooling/scripts/format_file.py`
   from the project root. Expect a content diff on any file that
   contains multi-line method-call args or string concatenations
   — JDT's wrap indent moves from +8 to +4 per level, which
   re-formats the affected lines. For typical Senzing Java
   codebases this means **most non-trivial source files will
   re-flow at least one wrap**; review the generated diff in
   focused chunks (per-package or per-pattern) rather than as a
   single monolithic commit.
3. Re-run `mvn -Pcheckstyle validate` from the project root.
   `LineLength` violations introduced by the 0.2.2 over-indent
   should clear. Any remaining `LineLength` violations are
   source-side issues not addressed by this PR — typically:
   - long string literals that exceed 80 chars even at the
     spec's correct indent (shorten or split),
   - generic type parameter lists on class declarations that
     JDT does not wrap (`alignment_for_type_parameters=0` is
     unchanged in this release; if your project has these,
     hand-wrap or wrap in `// @formatter:off` /
     `// @formatter:on`).

## [0.2.2] - 2026-05-04

**Note:** This release fixes two orchestrator regressions that
surfaced when adopting the standards in a consumer project.
Running
`format_file.py` (bulk mode) against a codebase that **passes**
`mvn -Pcheckstyle validate` was producing **123 checkstyle
violations** across the same codebase — contradicting the
orchestrator's "compliant in, compliant out" contract. Both root
causes are inside the standards repo (the JDT profile and one
override script); consumer projects need only bump the submodule
pin.

### Fixed

- `tooling/ide/java-formatter.xml` — flipped four
  `insert_new_line_before_*` keys (catch/else/finally/while) from
  `insert` to `do not insert` so the JDT pass keeps `} catch`,
  `} else`, `} finally`, and `} while` (in `do/while`) on the
  same line as the closing brace. The shared
  `senzing-checkstyle.xml` rule `RightCurly{option=same}`
  requires same-line braces for `LITERAL_TRY`, `LITERAL_CATCH`,
  `LITERAL_FINALLY`, `LITERAL_IF`, `LITERAL_ELSE`, and
  `LITERAL_DO`. Before this fix, every try/catch and if/else
  block the JDT pass touched produced a checkstyle violation.

- `tooling/ide/java-formatter.xml` — flipped
  `format_guardian_clause_on_one_line` from `true` to `false`.
  With `true`, JDT was collapsing
  `if (cond) {\n stmt;\n }` (a Tier 2 braced shape) to
  `if (cond) { stmt; }` (a single-line braced shape that's
  neither Tier 1 nor Tier 2 of the Senzing standard). The
  override script `fix_need_braces.py` couldn't recognize the
  collapsed shape, so the result stayed on disk. With `false`
  JDT leaves the multi-line braced form alone, which the script
  now picks up (see below) and converts to Tier 1.

- `tooling/scripts/fix_need_braces.py` — added a new pass that
  detects the multi-line braced
  `if (cond) {\n stmt;\n }` shape and collapses to Tier 1
  brace-less form `if (cond) stmt;` when:
  - `stmt` is a short-circuit statement (`return`, `continue`,
    `break`, `throw`),
  - no `else` clause is paired with the `if`,
  - the brace-less form fits within 80 characters,
  - no comments or blank lines sit between the header, the body,
    or the closing brace (those would be lost in the collapse —
    the braced form is preserved when they're present).

  Note: this script targets the multi-line braced shape that JDT
  produces with `format_guardian_clause_on_one_line=false`. The
  full orchestrator (`format_file.py`) is the supported entry
  point for end-to-end formatting; running `fix_need_braces.py`
  standalone against a file that contains a single-line braced
  `if (cond) { stmt; }` will leave it unchanged.

- `tooling/ide/java-formatter.xml` line 306 — typo fix for an
  Eclipse JDT key. The previous spelling
  `keep_imple_if_on_one_line` was unrecognized by JDT and
  silently fell back to the default (which happened to match the
  intended `false`, so the bug was harmless). Renamed to the
  correct `keep_simple_if_on_one_line` so the value is actually
  applied.

### Changed

- `tooling/jdt-formatter/pom.xml` — bumps the Eclipse JDT
  dependency `org.eclipse.jdt:org.eclipse.jdt.core` from `3.42.0`
  to `3.45.0`. Routine version bump to stay current on the
  Eclipse 3.x line; no formatter behavior change observed (all 7
  orchestrator pipeline fixtures produce byte-identical output
  against the new dep).

### Tests

- `tooling/scripts/tests/fixtures/need_braces/` — 13 new
  fixtures cover the new behavior:
  - `10_braced_short_circuit_collapses_to_tier1` (return body)
  - `11_braced_non_short_circuit_kept` (method-call and
    assignment bodies stay braced)
  - `12_braced_if_else_pair_kept` (paired `else` blocks the
    collapse — both branches stay braced per the if/else rule)
  - `13_braced_short_circuit_too_long_kept` (line would exceed
    80 chars — stays braced)
  - `14_braced_short_circuit_with_comment_kept` (comment between
    header and body — stays braced to preserve the comment)
  - `15`/`16`/`17_braced_short_circuit_*` — `continue`, `break`,
    and `throw` body forms.
  - `18_braced_else_if_chain_kept` (`if {…} else if {…}` ladder
    — `m_close` correctly fails on `} else if (...) {` so neither
    branch collapses).
  - `19_braced_short_circuit_with_blank_line_kept` (blank line
    between header and body — collapse aborts).
  - `20_braced_short_circuit_trailing_comment_kept` (comment
    between body and close brace — collapse aborts).
  - `21_braced_short_circuit_nested_collapses` (nested braced
    short-circuit — outer kept, inner collapses to Tier 1).
  - `22_braced_short_circuit_with_paired_else_kept` (paired
    `else` whose `if` body would otherwise be Tier-1-eligible,
    in Allman form with `}` and `else` on separate lines — the
    `has_else` lookahead blocks the collapse, both branches
    stay braced. Fixture 12 covers the same case in the more
    common same-line `} else {` shape; fixture 22 specifically
    exercises the lookahead path that defends against legacy
    or hand-edited Allman-style sources).
- `tooling/scripts/tests/fixtures/orchestrator/` — three new
  end-to-end pipeline fixtures:
  - `05_keep_same_line_catch_else_finally`
  - `06_keep_same_line_do_while`
  - `07_braced_short_circuit_collapses`
- Total test count rises from 208 (0.2.1) to 253. (Each
  fixture is exercised by both its per-script test and the
  `test_idempotency.py::test_double_pass_converges`
  cross-script idempotency test, so each new need_braces
  fixture adds two tests.)

### Stylistic notes — investigated, deliberately not changed

The original regression report flagged two further "lower
priority, not failing checkstyle" stylistic differences. Both
were investigated; neither has a one-line JDT profile fix that
preserves the exact previous output without other regressions:

- **Hand-tuned column alignment of related field assignments**
  (`this.readWriteLock  = ...` / `this.instanceName   = ...`):
  JDT collapses extra whitespace by default. Setting
  `align_assignment_statements_on_columns=true` would auto-align
  but applies a JDT-internal scheme to _every_ assignment block,
  not just the ones the developer hand-tuned. The supported way
  to preserve developer-tuned alignment is to wrap the block in
  `// @formatter:off` … `// @formatter:on` (the profile already
  has `use_on_off_tags=true`).

- **Continuation-indent style change in long expressions and
  string concatenation**: the consumer project's source pre-fix
  used 4-space single-indent continuation, but the canonical
  `docs/java-coding-standards.md` rule (line 314) is **8 spaces
  (double indent)**. JDT applies the documented rule, so the
  diff against the prior code is JDT _correcting_ pre-existing
  non-compliance, not introducing regression. The corrected
  indent does push some lines over 80 characters when the
  literal text is too long; those need source-side fixes
  (shorter strings or different break points), not profile
  tuning.

### Migration

Adopting projects that pinned the standards submodule to
`v0.2.1` and ran the bulk orchestrator should:

1. Bump the submodule pin to `v0.2.2`.
2. Re-run `python3 .java-coding-standards/tooling/scripts/format_file.py`
   from the project root. Expect to see content changes from the
   continuation-indent and Tier 1 collapse fixes, and from any
   pre-existing source code that wasn't fully standards-compliant
   already.
3. Re-run `mvn -Pcheckstyle validate` from the project root.
   Files that were correctable should pass; any remaining
   violations are source-side issues to fix by hand (typically:
   long string literals that no longer fit at 8-space
   continuation indent).

If you hit a `LineLength` violation that JDT can't fix
automatically, shorten the literal, or wrap a deliberately-aligned
block in `// @formatter:off` / `// @formatter:on` if preserving
the layout matters more than a few characters of width.

## [0.2.1] - 2026-05-01

**Note:** This is a small follow-up to 0.2.0 that fixes the
layered-suppressions design so the project-local
`checkstyle-suppressions-local.xml` extension point actually takes
effect. 0.2.0 wired both the shared baseline and the project-local
file into `maven-checkstyle-plugin` 3.6.0 via a comma-separated
`<suppressionsLocation>` value, but the plugin silently honored
only the first path — generated-file carve-outs (e.g.
auto-generated wrapper classes in adopting projects) never
engaged. The fix
moves the wiring inside `senzing-checkstyle.xml` itself, where
checkstyle loads the filters reliably.

### Fixed

- `checkstyle/senzing-checkstyle.xml` now declares two
  `<module name="SuppressionFilter">` entries directly. The first
  loads the shared `senzing-checkstyle-suppressions.xml` via the
  canonical submodule mount path
  (`.java-coding-standards/checkstyle/senzing-checkstyle-suppressions.xml`),
  resolved relative to the Maven working directory. The second
  loads `checkstyle-suppressions-local.xml` from the project root
  the same way, with `optional="true"` so projects without a
  project-local file don't fail. (An earlier draft tried
  `${samedir}` for the shared path, but
  `maven-checkstyle-plugin` 3.6.0 does not auto-populate that
  property in this configuration — the working-directory-relative
  path is the reliable mechanism.)

### Changed

- `adoption/claude-md-templates/pom-checkstyle-profile.xml` no
  longer sets `<suppressionsLocation>`. The consumer pom is
  simpler — only `<configLocation>` is required. The header
  comment documents the new mechanism and notes that this
  supersedes the broken comma-separated wiring.
- `adoption/adopt-standards-prompt.md` step 3 (pom wiring) and
  step 11 (generated-file exclusions) updated to describe the new
  flow: create `checkstyle-suppressions-local.xml` at the project
  root and the shared config picks it up automatically — no pom
  edit required. When replacing an older checkstyle profile,
  delete any leftover `<suppressionsLocation>` line.
- `tooling/jdt-formatter/pom.xml` bumped from 0.2.0 to 0.2.1.
  `format_file.py` reads this version at runtime to construct the
  GitHub Release URL it downloads the JAR from
  (`.../releases/download/v<version>/jdt-formatter.jar`); the pom
  version must match the git tag.

### Migration

Adopting projects that pinned the standards submodule to
`v0.2.0` and ran the adoption flow at that version need to:

1. Bump the submodule pin to `v0.2.1`.
2. Re-run `/init-java`, or manually drop the
   `<suppressionsLocation>` line from the `checkstyle` profile in
   their `pom.xml`. Leaving it in is harmless (the plugin
   parameter becomes a no-op once the embedded filters fire) but
   misleading.
3. Re-run `mvn -Pcheckstyle validate` **from the project root**
   (not a sub-module directory — both suppressions paths now
   resolve relative to the Maven working directory). Project-local
   `checkstyle-suppressions-local.xml` rules will engage for the
   first time — confirm no regressions surface (e.g. files that
   were silently checked at 0.2.0 because the project-local
   suppressions weren't loading may now report new violations
   that the suppressions are explicitly silencing).

## [0.2.0] - 2026-04-30

**Note:** This release closes the longstanding gap that the
bulk-format Python scripts didn't actually format Java code —
only brace placement, javadoc reflow, and short-circuit `if`
rules. A file with mis-indented code or lines longer than 80
characters passed through the orchestrator unchanged, leaving
developers to chase those issues by hand or via VS Code's
built-in formatter (which itself was disabled due to
brace-placement conflicts).

The orchestrator is now a true single-command formatter. Running
`format_file.py path/to/File.java` produces a file that satisfies
`mvn -Pcheckstyle validate`, regardless of caller (CLI, VS Code
runonsave, Claude Code PostToolUse hook, CI pre-commit).

### Added

- `tooling/jdt-formatter/` — small Java CLI shim around the
  Eclipse JDT formatter
  (`org.eclipse.jdt:org.eclipse.jdt.core 3.42.0`).
  Reads the existing `tooling/ide/java-formatter.xml` profile
  and formats Java files in place. Source-only — the built fat
  JAR is published as a GitHub Release asset (see
  Release-asset distribution below) and never committed.
- `tooling/scripts/tests/test_format_file_jdt_pipeline.py` — new
  pytest module covering the orchestrator's combined
  JDT-then-scripts behavior, including the user-reported failure
  modes (over-indented brace, long line, bad spacing, missing
  braces around assignment-style if body) and a baseline-excludes
  protection check.
- `tooling/scripts/tests/test_jar_resolution.py` — unit tests for
  the JAR resolution helpers (cache hit, SHA-256 verification,
  download failure cleanup, version parsing).
- `tooling/scripts/tests/fixtures/orchestrator/` — fixture corpus
  for the pipeline tests (byte-comparable input.java/expected.java
  pairs).
- `.github/workflows/release.yaml` — on `v*` tag push, builds the
  JDT formatter JAR, computes its SHA-256, and publishes both as
  attachments on a GitHub Release. Triggered by the maintainer
  cutting a tag; no auto-commit of binaries.

### Changed

- `tooling/scripts/format_file.py` — orchestrator now runs an
  Eclipse JDT formatter pass first (general Java formatting:
  indent, line wrap, continuation-indent, ternary tiers,
  operator-on-continuation, alignment, whitespace), then the
  existing five `fix_*.py` scripts in canonical order
  (overrides: Allman brace placement, javadoc no-orphan reflow,
  short-circuit `if` rules). The five scripts are unchanged in
  behavior; their 190-test corpus is unchanged.
- `tooling/scripts/format_file.py` — JAR resolution: tries (1) a
  local Maven build at `tooling/jdt-formatter/target/jdt-formatter.jar`,
  (2) a cached download, (3) download from the matching GitHub
  Release with SHA-256 verification, (4) a Maven build-from-source
  fallback. Cache directory honors `XDG_CACHE_HOME` and a project-
  specific `SENZING_STANDARDS_CACHE_DIR` env var.
- `adoption/claude-md-templates/vscode-settings-snippet.json` —
  comment block clarifies the rationale for keeping
  `[java].editor.formatOnSave: false`: redhat.java's built-in
  format-on-save would run JDT a second time redundantly with
  emeraldwalk.runonsave invoking the orchestrator. The
  orchestrator runs JDT once internally with the right ordering.
- `.github/workflows/pytest.yaml` — adds a JDK 17 setup step and
  builds `jdt-formatter.jar` from source before invoking pytest,
  populating the local-build resolution path the suite expects.
- `.github/dependabot.yml` — Maven `directory` retargeted from
  `/` (no manifest) to `/tooling/jdt-formatter`. Dependabot now
  tracks `org.eclipse.jdt:org.eclipse.jdt.core` with the
  standard 21-day cooldown.

### Removed

- `tooling/jdt-formatter/jdt-formatter.jar` — the previously-
  committed binary. JARs are no longer in git history; they live
  on GitHub Releases. Addresses the supply-chain concern that
  Dependabot bumps were auto-committing opaque (un-reviewable)
  binary content.
- `.github/workflows/rebuild-jdt-formatter-jar.yaml` — no longer
  needed; the JAR isn't committed, so there's nothing to keep in
  sync on a Dependabot PR. The release workflow handles JAR
  publishing on demand.

### Release-asset distribution

The JDT formatter JAR is published as a GitHub Release asset
rather than committed to git. For each `v*` tag:

- `release.yaml` builds the JAR from source under
  `tooling/jdt-formatter/`.
- Computes a SHA-256 digest, written to a `.sha256` sidecar.
- Creates the GitHub Release and attaches both
  `jdt-formatter.jar` and `jdt-formatter.jar.sha256`.

`format_file.py` downloads the JAR (and sidecar) from the release
matching the version pinned in `tooling/jdt-formatter/pom.xml`,
verifies the SHA-256, and caches the result under
`~/.cache/senzing-java-coding-standards/`. Subsequent invocations
are zero-network. Override the cache location with
`SENZING_STANDARDS_CACHE_DIR`; override the release URL base with
`SENZING_STANDARDS_RELEASE_BASE` (for forks or air-gapped mirrors).

Why this matters: a compromised Maven dependency picked up by a
Dependabot bump used to be auto-committed as opaque binary
content with no human review. Now Dependabot bumps update only
`pom.xml` (text, reviewable) and the JAR is rebuilt deterministically
when a maintainer cuts a release tag.

### Migration

Consumer projects bumping their submodule pin to this release
will, on next `format_file.py` invocation:

1. Download the JAR from `https://github.com/senzing-garage/java-coding-standards/releases/download/v0.2.0/jdt-formatter.jar`
   (one-time per machine; cached afterward).
2. Pick up the JDT pass automatically — no further consumer
   action required.
3. Produce a one-time format-compliance diff for any source
   that wasn't previously fully compliant (especially indent,
   line wrap, alignment). Commit as a follow-up "format
   compliance" pass.
4. Subsequent runs are idempotent (verified by the pipeline
   test corpus).

JDK 17+ is required (already required for any consumer's Maven
build). For air-gapped environments, run `mvn package` once in
`tooling/jdt-formatter/` to populate the local build path; the
orchestrator finds it before attempting the download.

## [0.1.0] - 2026-04-30

**Note:** First substantive release. The `[0.0.0]` entry below was
the senzing-garage repository-creation placeholder; this release
ships the actual standards content, tooling, FAQ server, adoption
playbook, and pytest suite.

### Added

- Initial directory layout: `checkstyle/`, `docs/`, `tooling/`, `mcp/`,
  `adoption/`.
- Canonical `docs/java-coding-standards.md` (912-line standards doc).
- Shared FAQs:
  `building/java-formatting-standards`,
  `building/javadoc-reflow-conventions`,
  `conventions/adding-new-faqs`,
  `testing/system-stubs-and-output-capture`.
- Bulk-format Python scripts in `tooling/scripts/`:
  `fix_allman_braces`, `fix_javadoc_reflow`, `fix_javadoc_inline_tags`,
  `fix_javadoc_tags`, `fix_need_braces`, plus the
  `format_file.py` orchestrator and the shared `_cli.py` helper.
- Generic FAQ MCP server (`mcp/faq_server.py`) with `--server-name`,
  `--faqs-dir`, `--shared-faqs-dir` CLI args and PEP 723 inline
  metadata pinning `mcp==1.27.0`.
- Eclipse JDT formatter profile at `tooling/ide/java-formatter.xml`.
- Adoption playbook: `ADOPTION.md`, `adopt-standards-prompt.md`,
  `slash-commands/init-java.md`, `claude-md-templates/`,
  `verification-checklist.md`.
- `SECURITY.md` documenting the maintained invariants.
- `README.md` with the consumer-adoption quickstart.
- `tooling/scripts/tests/` — pytest suite (190 tests) for the
  bulk-format scripts: per-script fixture-driven cases, helper
  unit tests, idempotency cross-cut, and orchestrator tests.
  43 fixture pairs across the five scripts. Required to pass
  before merge via `.github/workflows/pytest.yaml` (Python
  3.10–3.13 × ubuntu-latest + macos-latest matrix).
- `tooling/scripts/_cli.py` `BASELINE_EXCLUDES` — always-applied
  exclusion patterns covering `tooling/scripts/tests/fixtures/**`
  and `target/**`. Fixtures must stay deliberately non-compliant;
  without these, auto-format hooks running `format_file.py`
  silently rewrite fixture inputs.
- `CONTRIBUTING.md` "Testing" section documenting how to run the
  suite, the test layout, and how to add new fixtures.

### Changed

- `tooling/scripts/_cli.py` `_excluded()` — leading-`**/` patterns
  now also match at path depth zero (gitignore-style approximation),
  so `**/fixtures/**` matches a top-level `fixtures/foo.java`.
- `tooling/scripts/fix_allman_braces.py` — corrected wrong-indent
  Allman split on wrapped control-flow conditions and method
  parameter lists. Replaced the `'(' in stripped` heuristic with a
  paren-balance check, added `find_wrap_opener_indent()` for
  paren-balance walk-back through nested wraps, and added a Case 5
  cleanup pass that re-aligns previously-buggy outputs from older
  script versions.
- `adoption/adopt-standards-prompt.md` — Step 7 (.gitignore) is no
  longer a strict no-op: it adds no new rules but mandates
  `git check-ignore -v` against each created path and `!` exception
  lines for any matches. Step 13 documents that the orchestrator
  smoke test will produce a non-zero diff for projects coming from
  older script vintages, with a second-pass idempotency gate.
- `adoption/claude-md-templates/claude-hooks-snippet.json` — the
  SessionStart freshness fetch runs
  `git -c http.lowSpeedLimit=1000 http.lowSpeedTime=3 fetch`,
  so it aborts after 3 s in slow or unreliable network conditions
  instead of hanging on a degraded connection.

## [0.0.0] - 2026-04-29

### Changes/Additions/Fixes in version 0.0.0

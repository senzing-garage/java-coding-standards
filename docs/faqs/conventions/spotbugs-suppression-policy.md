# SpotBugs Suppression Policy

`spotbugs-exclude.xml` is **not** a place to put findings you do not want to deal with. The `spotbugs` profile binds `check` to `verify` and gates at `failThreshold High`, so a High finding now fails the build — and the cheapest way to make a red build green is to add a `<Match>`. Every entry you add is a finding nobody will look at again.

## Rule

When SpotBugs flags something, **ask in order**:

1. **Is it a real defect in code we own?** Then fix the code. This is the answer most of the time. It is almost always the answer for a `findsecbugs` finding, which describes an exploitable shape rather than a style preference.
2. **Is it in code we did not write?** Generated sources, vendored code. Suppress the **whole package**, not finding by finding — a per-finding list goes stale the moment the generator runs again. Use `<Package name="~com\.example\.generated(\..*)?"/>` — the leading `~` makes it a regex, and the `(\..*)?` is what reaches nested packages without also reaching siblings. A bare `com.example.generated` matches only the classes directly in it; a trailing `.*` would also swallow a sibling such as `com.example.generated_v2`. Do **not** reach for `<Source name="~.*/target/generated-sources/.*"/>`: a path pattern only matches when SpotBugs was given the `addSourceDirs` source path, which needs `<addSourceDirs>true</addSourceDirs>` in the profile, so without it the entry is inert and the build stays red. And do **not** reach for `<onlyAnalyze>` — it is an **allowlist** of what to analyze, not a way to exclude, and getting its syntax subtly wrong silently drops code from analysis with a green build.
3. **Is it correct about the code and wrong about the risk?** Suppress the **one** class, method and bug pattern, and write the reason next to it. The reason is the point: it lets a later reader re-evaluate the call rather than inherit it. Without one, the entry is indistinguishable from rule 1.

Nothing else belongs in the file. "It has always been like that" and "the build was red" are rule 1 wearing a hat.

Test sources are not analyzed at all: `includeTests` defaults to `false` and nothing in the template sets it. A High finding in a test therefore means someone enabled `includeTests`; find out why before doing anything else.

## Mechanics

- **There is no exclude file until a project needs one.** Start from `.java-coding-standards/adoption/claude-md-templates/spotbugs-exclude-template.xml`, copy it to the module root as `spotbugs-exclude.xml`, and add the `<excludeFilterFile>` line **in the same change** — a line naming a file that does not exist fails the build, on any invocation that runs the analysis.
- The line goes in the plugin-level `<configuration>`, beside `<failThreshold>`, never inside the `<execution>`. A direct `mvn -Pspotbugs spotbugs:check` runs under the `default-cli` execution and reads plugin-level configuration only.
- Anchor the path to `${project.basedir}` so it resolves whichever directory `mvn` is invoked from. A bare relative name would not: SpotBugs tries the Maven invocation directory first and the module's own basedir second, so in a multi-module build run from the root a root-level file silently shadows every module's own. `${project.basedir}` is per-module. Every project using this profile today is single-module, so the file sits beside the one pom. **Multi-module is untested**: the line must not sit in a parent the other modules inherit, because inherited it demands a file beside every one of them — but the adoption prompt installs profiles into the top-level pom, so a child needs its own `spotbugs` profile stanza to carry the line, and how Maven merges a same-id profile declared in both is worth confirming before relying on it.
- **Do not delete the file** while the `<excludeFilterFile>` line still names it. Remove both together, or leave an empty filter in place.

## Examples

| Finding                                                                                    | Rule | Action                                                                    |
| ------------------------------------------------------------------------------------------ | ---- | ------------------------------------------------------------------------- |
| `EI_EXPOSE_REP` on a getter returning an internal array                                    | 1    | Return a copy                                                             |
| Anything in a generated package                                                            | 2    | One `<Match>` on `<Package name="~com\.example\.generated(\..*)?"/>`      |
| `NP_NULL_ON_SOME_PATH` where a class invariant the analyzer cannot see guarantees non-null | 3    | One `<Match>` on class + method + pattern, with the invariant written out |

## Alternative worth knowing

`@SuppressFBWarnings(value = "...", justification = "...")` from `com.github.spotbugs:spotbugs-annotations` puts a rule-3 suppression on the method it excuses, where it shows up in the diff that introduces it and cannot drift from the code. It costs a `provided`-scope dependency and cannot express rule 2. Either is acceptable for rule 3; prefer the annotation when the suppression is about one method's semantics.

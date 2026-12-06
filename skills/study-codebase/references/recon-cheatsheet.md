# Recon cheatsheet — language-agnostic codebase reconnaissance

Use in Phase 1 (Reconnaissance). Goal: gather raw signals with glob/grep/codegraph, not by reading every file.

## Manifests by language (detect stack fast)

| Language | Manifests / markers |
|----------|---------------------|
| Node/JS/TS | package.json, yarn.lock, pnpm-lock.yaml, tsconfig.json |
| Go | go.mod, go.sum |
| Rust | Cargo.toml |
| Python | pyproject.toml, setup.py, setup.cfg, requirements.txt, Pipfile, poetry.lock |
| Java | pom.xml (Maven), build.gradle (Gradle) |
| Ruby | Gemfile, gemspec |
| PHP | composer.json |
| Elixir | mix.exs |
| Dart/Flutter | pubspec.yaml |
| C/C++ | CMakeLists.txt, Makefile, configure.ac |
| C# | .csproj, *.sln |
| Swift | Package.swift |
| Generic | Makefile, Dockerfile, docker-compose.yml, .github/workflows/, .gitlab-ci.yml, Jenkinsfile |

## Entry-point patterns

| Kind | Look for |
|------|----------|
| HTTP app | routes files (routes/*, app/routes, router), controllers, server bootstrap (index.js/ts, main.py, app.py, server.go, main.go) |
| CLI | bin/, cli/, cmd/, main with argparse/commander/cobra, entry_points in pyproject |
| Web framework | Django `manage.py` + urls.py; Rails `config/routes.rb`; Express/Fastify/Next `app.js`/`pages/`; Laravel `routes/`; Spring `@Controller`/`@RestController`; Go `net/http`/gin/echo |
| Background jobs | workers, queue consumers, celery/cron/APScheduler configs, kafka consumers |
| Tests | tests/, test/, __tests__/, *_test.*, *_spec.*, test runners in manifests (pytest, jest, vitest, go test, cargo test, rspec) |

## Grep patterns that find "where X is" fast

- Unique UI string / error message -> handler that owns it: `rg "exact error text"`
- Route registration: `rg "router\.(get|post|put|delete)"`, `rg "@(Get|Post|Put|Delete)Mapping"`, `rg "add_route|route\("`
- Config keys: `rg "some_config_key"`
- DB tables/columns: `rg "table_name|column_name"`
- Events/queues: `rg "dispatch|publish|emit|queue"`

## Flow tracing method (Phase 3)

1. Start at an edge you can see: a URL, a CLI command, a button label, an error message. Search for its unique string.
2. Follow the call chain forward: handler -> service -> repository/model -> storage -> events/notifications. Use codegraph_explore if a `.codegraph/` index exists (call flow is indexed and cheap); otherwise `rg` for definitions and usages, then read only the functions on the path.
3. Record each hop with an exact `path:line`.
4. Verify the hop actually executes (check for branch conditions, guards, middleware) — don't assume the happy path.

## Per-language hints

- **Python**: entry via module `__main__`, `manage.py`, `app = Flask(...)`. Watch `@app.route`, `@router.post`. Type hints + dataclasses often mark domain boundaries.
- **JS/TS**: `package.json` "scripts" + "main", `src/index.ts`, Next.js `app/` or `pages/`, route handlers in `app/api/**/route.ts`. Watch barrel files (`index.ts` re-exports).
- **Go**: `cmd/` holds binaries, `internal/` holds private packages — a strong convention for module boundaries.
- **Rust**: `src/main.rs` / `src/lib.rs`, `cargo.toml` deps, modules via `mod` declarations.
- **Java/Kotlin**: entry via `public static void main`, Spring `@SpringBootApplication`, controllers under `*Controller.java`.
- **PHP**: `composer.json` autoload, Laravel `routes/` + `artisan`, `index.php` front controller.
- **Ruby**: Rails `config/routes.rb`, `Gemfile`; entry via `bin/rails`.
- **Multi-language repos**: treat each language's module as a subsystem; note the integration boundary (HTTP, shared DB, message queue).

## Class-bearing detection (decides whether to add the Classes section)

In Phase 1, determine whether the repo's dominant language is class-bearing
(a `class` keyword, or structs-with-methods). If yes, the study doc gets a
**Classes** section (see `section-templates.md`); if no, function-only index.

| Language | Class-bearing constructs to detect | Grep pattern |
|----------|------------------------------------|--------------|
| Python | classes | `^\s*class \w+` |
| Java / Kotlin | classes, records, data classes | `\b(class|record)\s+\w+` |
| C# | classes, records, structs | `\b(class|record|struct)\s+\w+` |
| C++ | classes, structs (with methods) | `\b(class|struct)\s+\w+` |
| PHP | classes | `\bclass\s+\w+` |
| Ruby | classes | `^\s*class \w+` |
| Swift | classes and structs (both have methods) | `\b(class|struct)\s+\w+` |
| Dart | classes | `^\s*class \w+` |
| TypeScript/JS | classes | `\bclass\s+\w+` |
| Go | structs + their methods | `^\s*type \w+ struct` and `func \([^)]*\) \w+` |
| Rust | structs + `impl` blocks | `^\s*(pub\s+)?struct \w+` and `^\s*impl` |
| Not class-bearing | C, Elixir, Erlang, Go without methods, shell, SQL, etc. | — |

Rules of thumb:

- Count matches across the source tree (bounded grep, not read-everything).
  A handful of `class` hits in one library doesn't make a JS repo
  class-first — trust the dominant pattern of the code.
- Structs-with-methods count as class-bearing (Go/Rust/Swift). Bare structs
  used only as data records (no methods) don't warrant per-type blocks —
  record them in Function Index / Database as needed instead.
- Interfaces/traits/protocols/abstract classes are **not** given their own
  blocks (the Classes section indexes concrete classes and structs-with-
  methods); mention them inside the blocks that implement them.

## Anti-patterns

- Reading every file "to be safe" — bounded exploration always.
- Transcribing lockfiles or vendor trees.
- Guessing a framework from the manifest when the code clearly uses something else — trust the code.
- Writing a path you haven't verified exists.

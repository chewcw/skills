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

## Anti-patterns

- Reading every file "to be safe" — bounded exploration always.
- Transcribing lockfiles or vendor trees.
- Guessing a framework from the manifest when the code clearly uses something else — trust the code.
- Writing a path you haven't verified exists.

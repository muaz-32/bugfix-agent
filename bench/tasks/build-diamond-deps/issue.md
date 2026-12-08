# Shared dependencies are built more than once

In our project both `test` and `package` depend on `compile`, and
`build(graph, ["test", "package"])` runs `compile` twice and the slow
`codegen` step three times. `affected(graph, "codegen")` also lists some
targets more than once. Each target should run once per build, still after
everything it depends on.

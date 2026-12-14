# `examples/compiler-and-ffi/tisc`

Checked-in `.tisc` files are **bytecode snapshots**, not the newcomer run path.

Prefer:

```bash
./build/t81 code run examples/core-language/hello_world.t81
```

or compile a fresh image:

```bash
./build/t81 code build examples/core-language/hello_world.t81 -o build/hello_world.tisc
./build/t81 vm run build/hello_world.tisc
```

`hello_world.tisc` and `basic_test.tisc` in this directory are regenerated from
`examples/core-language/hello_world.t81` and `examples/core-language/basic_test.t81`
when demos/CI need current bytecode (`cli/docker/demo.sh` uses hello). Other
`.tisc` files here may still trap `TypeFault` on today's VM; treat those as
historical snapshots, not golden compiler output.

## See also

- `docs/user-guide/quickstart/INSTALL.md`
- `examples/core-language/`

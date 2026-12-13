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

`hello_world.tisc` in this directory is regenerated from `examples/core-language/hello_world.t81` when the compiler output used by `cli/docker/demo.sh` (`t81 determinism verify-run`) needs to stay current. Other `.tisc` files here may trap `TypeFault` on today's VM; treat them as historical snapshots, not golden compiler output.

## See also

- `docs/user-guide/quickstart/INSTALL.md`
- `examples/core-language/`

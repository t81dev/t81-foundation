"""Exercise the native numeric, tensor, and VM bindings of the installed SDK."""

import unittest

import t81

SOURCE = """
fn main() -> i32 {
    var x = 10;
    var y = 20;
    return x + y;
}
"""

# T81Lang returns the result of main in R2.
RESULT_REGISTER = 2


class BindingsTest(unittest.TestCase):
    def test_t81int(self):
        a = t81.T81Int(42)
        b = t81.T81Int(10)
        self.assertEqual(int(a + b), 52)
        self.assertEqual(repr(a), "<t81.T81Int value=42>")

    def test_bigint_round_trips_signed_values(self):
        for value in (0, 1, -1, 2, -2, 10**18, -(10**18)):
            with self.subTest(value=value):
                self.assertEqual(int(t81.BigInt(value)), value)

    def test_t729tensor(self):
        tensor = t81.T729DynamicTensor([2, 2], [1.0, 2.0, 3.0, 4.0])
        self.assertEqual(tensor.shape, [2, 2])
        self.assertEqual(tensor.data, [1.0, 2.0, 3.0, 4.0])

    def test_vm_runs_compiled_program(self):
        vm = t81.make_interpreter_vm()
        vm.load_program(t81.compile(SOURCE))
        vm.run_to_halt()
        self.assertTrue(vm.halted)
        self.assertEqual(vm.get_register(RESULT_REGISTER), 30)
        self.assertTrue(vm.trace)

    def test_register_mutation_is_logged(self):
        vm = t81.make_interpreter_vm()
        vm.load_program(t81.compile(SOURCE))
        vm.set_register(1, 100)
        self.assertEqual(vm.get_register(1), 100)
        vm.run_to_halt()
        self.assertEqual(vm.get_register(RESULT_REGISTER), 30)
        self.assertTrue(any("register mutation R1" in entry for entry in vm.axion_log))


if __name__ == "__main__":
    unittest.main()

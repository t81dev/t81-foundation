"""Exercise the fixed-shape tensor bindings of the installed SDK."""

import unittest

import t81


class TensorTest(unittest.TestCase):
    def test_tensor1d3(self):
        tensor = t81.Tensor1D3(t81.T81Int(5))
        self.assertEqual(tensor.size(), 3)
        self.assertEqual(int(tensor[0]), 5)
        self.assertEqual(int(tensor @ tensor), 75)

    def test_tensor2d33(self):
        tensor = t81.Tensor2D33(t81.T81Int(1))
        tensor[1, 1] = t81.T81Int(42)
        self.assertEqual(int(tensor[1, 1]), 42)
        self.assertEqual(int((tensor + tensor)[1, 1]), 84)

    def test_matrix_vector_product(self):
        matrix = t81.Tensor2D33(t81.T81Int(2))
        vector = t81.Tensor1D3(t81.T81Int(3))
        product = matrix @ vector
        self.assertEqual([int(product[i]) for i in range(3)], [18, 18, 18])


if __name__ == "__main__":
    unittest.main()

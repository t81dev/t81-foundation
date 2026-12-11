"""Divisibility, primes, congruences, and the public-key arithmetic transform.

`rsa_encrypt` and `rsa_decrypt` are modular exponentiation. They are not a
custody, signature, or security implementation.
"""

from __future__ import annotations

from typing import Sequence


def divides(divisor: int, value: int) -> bool:
    if divisor == 0:
        raise ValueError("division by zero")
    return value % divisor == 0


def extended_gcd(left: int, right: int) -> tuple[int, int, int]:
    """Return (g, x, y) with g = gcd(left, right) = left*x + right*y, and g >= 0."""
    a, b = left, right
    x0, x1, y0, y1 = 1, 0, 0, 1
    while b:
        quot, rem = divmod(a, b)
        a, b = b, rem
        x0, x1 = x1, x0 - quot * x1
        y0, y1 = y1, y0 - quot * y1
    if a < 0:
        a, x0, y0 = -a, -x0, -y0
    return a, x0, y0


def _inverse(value: int, modulus: int) -> int:
    if modulus <= 0:
        raise ValueError("modulus must be positive")
    gcd, coef, _ = extended_gcd(value, modulus)
    if gcd != 1:
        raise ValueError("value has no modular inverse")
    return coef % modulus


def is_prime(value: int) -> bool:
    """Trial division. A finite primality test, not a probabilistic certificate."""
    if value <= 1:
        return False
    if value <= 3:
        return True
    if value % 2 == 0 or value % 3 == 0:
        return False
    factor = 5
    while factor * factor <= value:
        if value % factor == 0 or value % (factor + 2) == 0:
            return False
        factor += 6
    return True


def primes_up_to(limit: int) -> tuple[int, ...]:
    """Primes less than or equal to `limit`."""
    if limit < 2:
        return ()
    sieve = bytearray(b"\x01") * (limit + 1)
    sieve[0:2] = b"\x00\x00"
    for factor in range(2, int(limit**0.5) + 1):
        if sieve[factor]:
            start = factor * factor
            sieve[start : limit + 1 : factor] = b"\x00" * (((limit - start) // factor) + 1)
    return tuple(index for index, flag in enumerate(sieve) if flag)


def factorize(value: int) -> tuple[tuple[int, int], ...]:
    """Prime factorization as (prime, exponent) pairs, ascending."""
    if value < 2:
        raise ValueError("factorization requires an integer >= 2")
    factors: list[tuple[int, int]] = []
    rest = value
    factor = 2
    while factor * factor <= rest:
        exponent = 0
        while rest % factor == 0:
            rest //= factor
            exponent += 1
        if exponent:
            factors.append((factor, exponent))
        factor += 1 if factor == 2 else 2
    if rest > 1:
        factors.append((rest, 1))
    return tuple(factors)


def euler_phi(value: int) -> int:
    if value <= 0:
        raise ValueError("totient requires a positive integer")
    count = 0
    for candidate in range(value):
        if extended_gcd(candidate, value)[0] == 1:
            count += 1
    return count


def solve_linear_congruence(coefficient: int, target: int, modulus: int) -> tuple[int, ...]:
    """Solutions of coefficient * x ≡ target (mod modulus), in 0 .. modulus-1."""
    if modulus <= 0:
        raise ValueError("modulus must be positive")
    coefficient %= modulus
    target %= modulus
    gcd, coef, _ = extended_gcd(coefficient, modulus)
    if target % gcd != 0:
        return ()
    reduced = modulus // gcd
    base = (coef * (target // gcd)) % reduced
    return tuple(sorted((base + step * reduced) % modulus for step in range(gcd)))


def chinese_remainder(pairs: Sequence[tuple[int, int]]) -> int:
    """Unique solution modulo the product. Moduli must be pairwise coprime and positive."""
    if not pairs:
        raise ValueError("at least one congruence is required")
    moduli = []
    for _residue, modulus in pairs:
        if modulus <= 0:
            raise ValueError("modulus must be positive")
        moduli.append(modulus)
    for index, left in enumerate(moduli):
        for right in moduli[index + 1 :]:
            if extended_gcd(left, right)[0] != 1:
                raise ValueError("moduli must be pairwise coprime")
    product = 1
    for modulus in moduli:
        product *= modulus
    total = 0
    for residue, modulus in pairs:
        factor = product // modulus
        total += (residue % modulus) * factor * _inverse(factor, modulus)
    return total % product


def mod_pow(base: int, exponent: int, modulus: int) -> int:
    if modulus <= 0:
        raise ValueError("modulus must be positive")
    if exponent < 0:
        raise ValueError("exponent must be >= 0")
    return pow(base, exponent, modulus)


def integer_digits(value: int, base: int) -> tuple[int, ...]:
    """Standard positional digits, most significant first. No leading zeros except for 0."""
    if base < 2:
        raise ValueError("base must be >= 2")
    if value < 0:
        raise ValueError("value must be >= 0")
    if value == 0:
        return (0,)
    digits: list[int] = []
    while value:
        value, remainder = divmod(value, base)
        digits.append(remainder)
    digits.reverse()
    return tuple(digits)


def digits_to_int(digits: Sequence[int], base: int) -> int:
    if base < 2:
        raise ValueError("base must be >= 2")
    total = 0
    for digit in digits:
        if digit < 0 or digit >= base:
            raise ValueError("digit is outside the base")
        total = total * base + digit
    return total


def hash_mod(value: int, modulus: int) -> int:
    if modulus <= 0:
        raise ValueError("modulus must be positive")
    return value % modulus


def linear_congruential(
    seed: int, multiplier: int, increment: int, modulus: int, count: int
) -> tuple[int, ...]:
    """`count` steps of (multiplier * state + increment) mod modulus, after the seed."""
    if modulus <= 0 or count < 0:
        raise ValueError("modulus must be positive and count must be >= 0")
    state = seed % modulus
    values: list[int] = []
    for _ in range(count):
        state = (multiplier * state + increment) % modulus
        values.append(state)
    return tuple(values)


def weighted_check_digit(data: Sequence[int], weights: Sequence[int], modulus: int) -> int:
    """Digit c in 0..modulus-1 with sum(data_i * weights_i) + c * weights[-1] ≡ 0 (mod modulus)."""
    if modulus <= 0:
        raise ValueError("modulus must be positive")
    if len(weights) != len(data) + 1:
        raise ValueError("weights must contain one entry per data digit plus the check digit")
    total = sum(digit * weight for digit, weight in zip(data, weights))
    solutions = solve_linear_congruence(weights[-1], -total, modulus)
    if not solutions:
        raise ValueError("no check digit satisfies the weights")
    return solutions[0]


def rsa_private_exponent(prime_p: int, prime_q: int, public_exponent: int) -> tuple[int, int]:
    """Return (private exponent, modulus) for two distinct primes. Arithmetic only."""
    if prime_p == prime_q or not is_prime(prime_p) or not is_prime(prime_q):
        raise ValueError("RSA arithmetic here requires two distinct primes")
    phi = (prime_p - 1) * (prime_q - 1)
    private = _inverse(public_exponent, phi)
    return private, prime_p * prime_q


def rsa_encrypt(message: int, exponent: int, modulus: int) -> int:
    """Modular exponentiation of an integer message. Not a security implementation."""
    if modulus <= 1 or message < 0 or message >= modulus or exponent < 0:
        raise ValueError("message must lie in 0..modulus-1 and exponent must be >= 0")
    return pow(message, exponent, modulus)


def rsa_decrypt(cipher: int, exponent: int, modulus: int) -> int:
    """Modular exponentiation of an integer cipher. Not a security implementation."""
    return rsa_encrypt(cipher, exponent, modulus)


def affine_encrypt(value: int, multiplier: int, shift: int, modulus: int) -> int:
    """(multiplier * value + shift) mod modulus. Arithmetic on residue symbols, not a security primitive."""
    if modulus <= 0 or value < 0 or value >= modulus:
        raise ValueError("value must lie in 0..modulus-1")
    return (multiplier * value + shift) % modulus


def affine_decrypt(value: int, multiplier: int, shift: int, modulus: int) -> int:
    """Inverse of `affine_encrypt` when `multiplier` is coprime to the modulus."""
    if modulus <= 0 or value < 0 or value >= modulus:
        raise ValueError("value must lie in 0..modulus-1")
    inverse = _inverse(multiplier, modulus)
    return (inverse * ((value - shift) % modulus)) % modulus

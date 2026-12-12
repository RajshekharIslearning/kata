"""Unit tests for password hashing and verification (TC-AUTH-019, SEC-01)."""


def test_hash_password_returns_argon2id_hash_different_from_plaintext() -> None:
    """Verify hash_password produces an Argon2id encoded hash, not plaintext.

    Covers: TC-AUTH-019, SEC-01, DEC-004.
    """
    from app.core.security import hash_password

    plaintext = "SecurePass123"
    hashed = hash_password(plaintext)

    assert hashed != plaintext
    assert hashed.startswith("$argon2id$")


def test_hash_password_uses_random_salts() -> None:
    """Verify hashing the same password twice yields distinct salted hashes.

    Covers: TC-AUTH-019, SEC-01.
    """
    from app.core.security import hash_password

    first = hash_password("SecurePass123")
    second = hash_password("SecurePass123")

    assert first != second


def test_verify_password_accepts_match_and_rejects_mismatch() -> None:
    """Verify verify_password returns True only for the matching plaintext.

    Covers: TC-AUTH-019, SEC-01.
    """
    from app.core.security import hash_password, verify_password

    hashed = hash_password("SecurePass123")

    assert verify_password("SecurePass123", hashed) is True
    assert verify_password("WrongPass123", hashed) is False

import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError


password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
)


def utc_now() -> datetime:
    """Lấy thời gian UTC hiện tại rồi bỏ tzinfo theo quy ước lưu datetime naive trong database."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def validate_password_length(password: str) -> bool:
    """Kiểm tra mật khẩu đạt tối thiểu 10 ký tự theo contract đăng nhập."""
    return len(password) >= 10


def hash_password(password: str) -> str:
    """Băm mật khẩu bằng Argon2id với chi phí thời gian/bộ nhớ được cấu hình ở đầu module."""
    return password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Xác minh mật khẩu với hash; trả False khi sai mật khẩu hoặc hash bị lỗi định dạng."""
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, ValueError):
        return False


def new_session_id() -> str:
    """Sinh chuỗi session ngẫu nhiên khó đoán; giá trị này được dùng làm cookie phiên."""
    return secrets.token_urlsafe(32)


def new_csrf_token() -> str:
    """Sinh CSRF token ngẫu nhiên để client gửi kèm mỗi mutation cần bảo vệ."""
    return secrets.token_urlsafe(32)


def hash_csrf_token(token: str) -> str:
    """Băm CSRF token bằng SHA-256 để server lưu verifier thay vì lưu token thô."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def session_expiry(now: datetime | None = None) -> datetime:
    """Tính thời điểm hết hạn bằng cách cộng 12 giờ vào thời điểm UTC hiện tại hoặc được truyền vào."""
    return (now or utc_now()) + timedelta(hours=12)


def new_enrollment_code() -> str:
    """Sinh mã enrollment 8 ký tự bằng bộ chữ/số loại bỏ các ký tự dễ nhầm lẫn."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(8))


def enrollment_code_hash(code: str) -> str:
    """Tạo HMAC-SHA256 từ mã enrollment và pepper bí mật; từ chối nếu pepper thiếu hoặc ngắn hơn 32 byte."""
    pepper = os.getenv("OGK_ENROLLMENT_PEPPER", "").encode("utf-8")
    if len(pepper) < 32:
        raise ValueError("OGK_ENROLLMENT_PEPPER must contain at least 32 bytes")
    return hmac.new(pepper, code.encode("ascii"), hashlib.sha256).hexdigest()


def new_device_token() -> str:
    """Sinh token ngẫu nhiên dạng opaque dùng làm access token hoặc refresh token của device."""
    return secrets.token_urlsafe(32)


def hash_device_token(token: str) -> str:
    """Băm token thiết bị để database chỉ lưu verifier thay vì bearer secret dạng rõ."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

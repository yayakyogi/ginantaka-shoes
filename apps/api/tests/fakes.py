from dataclasses import dataclass, field

from app.services.email import EmailMessage

FAKE_ASSET_BASE_URL = "https://assets.test"


@dataclass
class InMemoryEmailService:
    """Test double for EmailService: keeps sent messages instead of delivering them."""

    messages: list[EmailMessage] = field(default_factory=list)

    def send(self, message: EmailMessage) -> None:
        self.messages.append(message)


@dataclass
class InMemoryStorageService:
    """Test double for StorageService (ADR 0004). No test talks to R2.

    `put(key)` simulates a client uploading to a presigned URL. Set `fail_deletes` to make
    `delete_object` raise, to prove callers log instead of failing.
    """

    objects: set[str] = field(default_factory=set)
    deleted: list[str] = field(default_factory=list)
    presigned: list[tuple[str, str, int]] = field(default_factory=list)
    fail_deletes: bool = False

    def put(self, key: str) -> str:
        self.objects.add(key)
        return key

    def presigned_put_url(self, key: str, content_type: str, expires_in: int) -> str:
        self.presigned.append((key, content_type, expires_in))
        return f"https://upload.test/{key}?expires={expires_in}"

    def object_exists(self, key: str) -> bool:
        return key in self.objects

    def delete_object(self, key: str) -> None:
        if self.fail_deletes:
            raise RuntimeError("storage is down")
        self.objects.discard(key)
        self.deleted.append(key)

    def public_url(self, key: str) -> str:
        return f"{FAKE_ASSET_BASE_URL}/{key}"

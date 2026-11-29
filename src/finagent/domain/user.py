
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4


# Enum — define permitted roles
# Authorization policies determine what each role can do.
class UserRole(str, Enum):
    CUSTOMER = "customer"
    REVIEWER = "reviewer"
    ADMIN = "admin"


# A dataclass automatically generates common methods such as the constructor and object representation.
@dataclass(frozen=True) # represent domain information
class User:
    identity_subject: str
    identity_issuer: str
    id: UUID = field(default_factory=uuid4) # Each new user receives a unique internal identifier.
    # Instead of allowing arbitrary role strings, the permitted business roles are defined.
    role: UserRole = UserRole.CUSTOMER
    is_active: bool = True
    created_at: datetime = field(
        # We store timestamps in UTC to avoid ambiguity related to time zones and daylight-saving time.
        default_factory=lambda: datetime.now(timezone.utc)
    )

    # This method executes after the dataclass is initialized.
    def __post_init__(self) -> None:
        if not self.identity_subject.strip():
            raise ValueError("Identity subject cannot be empty")

        if not self.identity_issuer.strip():
            raise ValueError("Identity issuer cannot be empty")

    # This method represents an explicit business operation: registering a customer.
    @classmethod
    def register_customer(cls, identity_subject: str, identity_issuer: str) -> "User":
        return cls(
            identity_subject=identity_subject,
            identity_issuer=identity_issuer,
            role=UserRole.CUSTOMER,
        )

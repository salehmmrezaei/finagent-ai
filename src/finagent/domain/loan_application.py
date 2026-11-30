
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID, uuid4

MAX_BIGINT = 2**63 - 1

class ApplicationStatus(str, Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    WITHDRAWN = "withdrawn"


class EmploymentType(str, Enum):
    PERMANENT = "permanent"
    FIXED_TERM = "fixed_term"
    SELF_EMPLOYED = "self_employed"
    UNEMPLOYED = "unemployed"
    RETIRED = "retired"
    OTHER = "other"


class IncomeBasis(str, Enum):
    NET = "net"
    GROSS = "gross"


class InvalidApplicationDataError(ValueError):
    pass


class InvalidApplicationTransitionError(ValueError):
    pass


@dataclass(frozen=True)
class ApplicationDetails:
    requested_amount_minor: int | None = None
    employment_type: EmploymentType | None = None
    monthly_income_minor: int | None = None
    income_basis: IncomeBasis | None = None
    currency: str = "EUR"

    def __post_init__(self) -> None:

        if self.currency != "EUR":
            raise InvalidApplicationDataError(
                "Only EUR is supported"
            )

        amount = self.requested_amount_minor

        if amount is not None and (
            type(amount) is not int
            or not 1 <= amount <= MAX_BIGINT
        ):
            raise InvalidApplicationDataError(
                "Requested amount must be positive integer cents "
                "within the supported storage range"
            )

        income = self.monthly_income_minor

        if income is not None and (
            type(income) is not int
            or not 0 <= income <= MAX_BIGINT
        ):
            raise InvalidApplicationDataError(
                "Income must be nonnegative integer cents "
                "within the supported storage range"
            )

        if self.employment_type is not None and not isinstance(
            self.employment_type, EmploymentType
        ):
            raise InvalidApplicationDataError(
                "Invalid employment type"
            )

        if self.income_basis is not None and not isinstance(
            self.income_basis, IncomeBasis
        ):
            raise InvalidApplicationDataError(
                "Invalid income basis"
            )

        if income is None and self.income_basis is not None:
            raise InvalidApplicationDataError(
                "Income basis requires an income amount"
            )


@dataclass(frozen=True)
class LoanApplication:
    customer_id: UUID
    conversation_id: UUID

    id: UUID = field(default_factory=uuid4)

    status: ApplicationStatus = ApplicationStatus.DRAFT

    details: ApplicationDetails = field(
        default_factory=ApplicationDetails
    )

    revision: int = 0

    created_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    updated_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @classmethod
    def create(
        cls,
        customer_id: UUID,
        conversation_id: UUID,
    ) -> "LoanApplication":

        now = datetime.now(timezone.utc)

        return cls(
            customer_id=customer_id,
            conversation_id=conversation_id,
            created_at=now,
            updated_at=now,
        )

    def _change(self, **changes) -> "LoanApplication":

        return replace(
            self,
            **changes,
            revision=self.revision + 1,
            updated_at=datetime.now(timezone.utc),
        )

    def activate(self) -> "LoanApplication":

        if self.status != ApplicationStatus.DRAFT:
            raise InvalidApplicationTransitionError(
                "Only draft applications can be activated"
            )

        return self._change(
            status=ApplicationStatus.ACTIVE
        )

    def update_details(
        self,
        details: ApplicationDetails,
    ) -> "LoanApplication":

        if self.status != ApplicationStatus.ACTIVE:
            raise InvalidApplicationTransitionError(
                "Only active applications can be updated"
            )

        if details == self.details:
            return self

        return self._change(details=details)

    def withdraw(self) -> "LoanApplication":

        if self.status == ApplicationStatus.WITHDRAWN:
            return self

        if self.status not in (
            ApplicationStatus.DRAFT,
            ApplicationStatus.ACTIVE,
        ):
            raise InvalidApplicationTransitionError(
                "Application cannot be withdrawn"
            )

        return self._change(
            status=ApplicationStatus.WITHDRAWN
        )

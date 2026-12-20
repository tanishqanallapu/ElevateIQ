
from enum import Enum
from pydantic import BaseModel, Field, model_validator
from config import MIN_FLOOR, MAX_FLOOR


class Direction(str, Enum):
    UP = "UP"
    DOWN = "DOWN"
    IDLE = "IDLE"


class RequestStatus(str, Enum):
    WAITING = "WAITING"
    ONBOARD = "ONBOARD"
    COMPLETED = "COMPLETED"


class PassengerRequest(BaseModel):
    request_id: str

    source: int = Field(ge=MIN_FLOOR, le=MAX_FLOOR)
    destination: int = Field(ge=MIN_FLOOR, le=MAX_FLOOR)

    arrival_time: float = Field(default=0, ge=0)
    status: RequestStatus = RequestStatus.WAITING

    pickup_time: float | None = None
    dropoff_time: float | None = None

    @model_validator(mode="after")
    def validate_request(self):
        if self.source == self.destination:
            raise ValueError(
                "Source and destination cannot be the same"
            )
        return self

    @property
    def direction(self):
        if self.destination > self.source:
            return Direction.UP
        return Direction.DOWN

    def waiting_time(self, current_time):
        if self.pickup_time is not None:
            return self.pickup_time - self.arrival_time

        return max(0, current_time - self.arrival_time)


class ElevatorState(BaseModel):
    current_floor: int = Field(
        default=MIN_FLOOR,
        ge=MIN_FLOOR,
        le=MAX_FLOOR
    )

    direction: Direction = Direction.IDLE
    current_time: float = Field(default=0, ge=0)

    requests: list[PassengerRequest] = Field(
        default_factory=list
    )

    distance_travelled: int = 0
    direction_changes: int = 0

    @property
    def waiting_requests(self):
        return [
            r for r in self.requests
            if r.status == RequestStatus.WAITING
            and r.arrival_time <= self.current_time
        ]

    @property
    def onboard_requests(self):
        return [
            r for r in self.requests
            if r.status == RequestStatus.ONBOARD
        ]

    @property
    def completed_requests(self):
        return [
            r for r in self.requests
            if r.status == RequestStatus.COMPLETED
        ]


class SchedulingDecision(BaseModel):
    strategy: str
    route: list[int] = Field(default_factory=list)
    reason: str = ""
    cost: float | None = None

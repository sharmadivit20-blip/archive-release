"""Typed evidence and decision contracts for an archive handoff."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

Kind = Literal["consent", "rights", "technical"]
Signal = Literal["clear", "hold", "unknown"]
KINDS = ("consent", "rights", "technical")


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Source(Contract):
    kind: Kind
    text: str = Field(min_length=1, max_length=1800)


class Packet(Contract):
    title: str = Field(min_length=1, max_length=100)
    sources: list[Source] = Field(min_length=1, max_length=3)

    @model_validator(mode="after")
    def unique_sources(self):
        if len({source.kind for source in self.sources}) != len(self.sources):
            raise ValueError("Each source type can occur only once.")
        return self


class Finding(Contract):
    kind: Kind
    signal: Signal
    quote: str = Field(max_length=240)


class Findings(Contract):
    findings: list[Finding] = Field(min_length=3, max_length=3)


class Review(Contract):
    verdict: Literal["recommend", "hold"]
    reason: str = Field(min_length=1, max_length=500)


class Advance(Contract):
    stage: Literal["extract", "review"]


class Decision(Contract):
    action: Literal["approve", "reject"]
    note: str = Field(min_length=1, max_length=300)
    verified: list[Kind] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def verify_criteria(self):
        expected = set(KINDS) if self.action == "approve" else set()
        if set(self.verified) != expected or len(self.verified) != len(expected):
            raise ValueError("Approval requires all three operator attestations.")
        self.verified = list(KINDS) if self.action == "approve" else []
        return self


EXACT_CLEAR = {
    "consent": "All participants signed the public distribution release.",
    "rights": "Public distribution rights were verified for all included material.",
    "technical": "The exported master passed playback and checksum verification.",
}

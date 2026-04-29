from pydantic import BaseModel, Field


class FeedbackRequest(BaseModel):
    transcript: str
    interviewer_notes: str | None = Field(default=None, description="Manual notes from the interviewer")
    interviewer_ratings: dict[str, int] | None = Field(default=None, description="Manual ratings from the interviewer e.g. {'technical': 8, 'communication': 7}")


class InterviewTopic(BaseModel):
    topic: str
    summary: str
    key_points: list[str]


class FeedbackResponse(BaseModel):
    technical_score: int = Field(..., ge=1, le=10)
    problem_solving_score: int = Field(..., ge=1, le=10)
    communication_score: int = Field(..., ge=1, le=10)
    confidence_score: int = Field(..., ge=1, le=10)
    description: str = Field(..., description="Overall performance summary")
    strengths: list[str]
    weaknesses: list[str]
    improvement_suggestions: list[str]
    cleaned_interview: list[InterviewTopic] = Field(..., description="Structured summary of the conversation")
    final_recommendation: str


class ReportRequest(BaseModel):
    feedback: FeedbackResponse
    transcript: str | None = None
    candidate_name: str = "Candidate"

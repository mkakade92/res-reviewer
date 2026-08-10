from pydantic import BaseModel, Field


class SectionFeedback(BaseModel):
    feedback: str = Field(...)
    suggestions: list[str] = Field(default_factory=list)
    socratic_questions: list[str] = Field(default_factory=list)


class AnalyzeResponse(BaseModel):
    summary: SectionFeedback
    skills: SectionFeedback
    experience: SectionFeedback
    education: SectionFeedback

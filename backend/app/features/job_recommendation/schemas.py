from typing import List, Optional

from pydantic import BaseModel, Field


class ResumeProfile(BaseModel):
    name: str = ""
    email: str = ""
    location: str = ""
    years_exp: str = ""
    skills: List[str] = Field(default_factory=list)


class JobCard(BaseModel):
    jobIndex: int
    rank: int
    title: str
    company: str
    location: str = ""
    workType: str = ""
    domain: str = ""
    experienceLevel: str = ""
    salary: str = ""
    skills: List[str] = Field(default_factory=list)
    matchingSkills: List[str] = Field(default_factory=list)
    summary: str = ""
    relevancePercent: Optional[int] = None


class JobDetail(JobCard):
    description: str = ""
    relevanceNote: str = ""
    relatedSkills: List[str] = Field(default_factory=list)


class RecommendResponse(BaseModel):
    sessionId: str
    profile: ResumeProfile
    jobs: List[JobCard]


class TailoredResumeResponse(BaseModel):
    jobIndex: int
    title: str
    company: str
    resumeMarkdown: str
    summary: str
    focus: List[str] = Field(default_factory=list)
    tailoredFromOriginal: bool = True
    usedLlm: bool = False
    downloadPath: str = ""

class SkillGapRole(BaseModel):
    jobIndex: int
    label: str
    company: str = ""
    matchPercent: int = 0


class PlanStrength(BaseModel):
    skill: str
    proof: str = ""


class RoadmapStep(BaseModel):
    order: int
    skill: str
    why: str = ""
    roles: List[str] = Field(default_factory=list)
    buildsOn: str = ""
    weeks: int = 2
    practice: str = ""


class SkillGapPlan(BaseModel):
    headline: str = ""
    encouragement: str = ""
    strengths: List[PlanStrength] = Field(default_factory=list)
    roadmap: List[RoadmapStep] = Field(default_factory=list)
    nextStep: str = ""
    usedLlm: bool = False
    backend: str = "grounded-fallback"


class SkillGapAnalysisResponse(BaseModel):
    sessionId: str
    jobsAnalyzed: int = 0
    roles: List[SkillGapRole] = Field(default_factory=list)
    plan: SkillGapPlan

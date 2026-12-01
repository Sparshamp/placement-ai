# app/features/interview_simulation/schemas.py
from typing import Optional
from pydantic import BaseModel

class StartResponse(BaseModel):
    sessionId: str
    intro: str
    question: str
    questionNum: int
    totalQuestions: int

class FeedbackDetail(BaseModel):
    verdict: str = "good"        # strong | good | needs_work | unrated
    wentWell: str = ""
    improve: str = ""

class AnswerResponse(BaseModel):
    feedback: str                # wentWell + improve, as one string for speech
    feedbackDetail: Optional[FeedbackDetail] = None
    emotion: dict
    nextQuestion: Optional[str] = None
    questionNum: int
    done: bool
    isFollowup: bool

class QuestionFeedback(BaseModel):
    question: str
    isFollowup: bool = False
    verdict: str = "good"
    wentWell: str = ""
    improve: str = ""

class ReportResponse(BaseModel):
    finalReport: str
    emotionSummary: dict
    questionFeedback: list[QuestionFeedback] = []

# Uncomment this to use edge TTS for TTS
'''class TTSRequest(BaseModel):
    text: str'''
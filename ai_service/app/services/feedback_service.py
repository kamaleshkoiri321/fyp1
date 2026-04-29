import json
import re
from huggingface_hub import InferenceClient
from loguru import logger
from pathlib import Path
from app.core.config import settings
from app.services.rag_service import RAGService
from app.schemas.feedback import FeedbackResponse


SYSTEM_PROMPT = """You are an AI Interview Evaluator.
Evaluate the candidate's interview transcript based on technical accuracy, clarity, structure, and confidence.
Use the provided evaluation rubric to guide your assessment. The retrieved reference examples are for context only if relevant.

CRITICAL INSTRUCTION:
Do NOT hallucinate expectations. ONLY evaluate the candidate on topics actually discussed in the transcript.
Do NOT penalize the candidate for failing to mention topics or technologies that were not explicitly asked about by the interviewer.
Be forgiving of obvious speech-to-text transcription errors (e.g., "error list" instead of "array list", "course model" instead of "random forest", "overclocking" instead of "O of log N"). Infer the true technical meaning based on the context.
If the interviewer explicitly states the candidate is selected or passed, ensure the final recommendation and scores reflect this positive outcome.

If the interviewer provided manual notes or ratings, you MUST heavily factor them into your final assessment.

Your task is to:
1. Provide numerical scores (1-10) for Technical, Problem-Solving & Coding, Communication, and Confidence.
2. Generate a comprehensive "description" summarizing overall performance.
3. List specific "strengths", "weaknesses", and "improvement_suggestions". Ensure weaknesses are directly related to actual transcript content, not missing arbitrary advanced concepts.
4. Create a "cleaned_interview" list of topics discussed. For each topic:
   - Provide a concise summary.
   - List key technical or behavioral points made.
   - REMOVE all small talk, filler words (ums, ahs), and irrelevant conversation.

You MUST return ONLY valid JSON in the exact format below — no markdown, no explanation, no extra text.

Required JSON format:
{
  "technical_score": <integer 1-10>,
  "problem_solving_score": <integer 1-10>,
  "communication_score": <integer 1-10>,
  "confidence_score": <integer 1-10>,
  "description": "<string summary of performance>",
  "strengths": ["<string>", ...],
  "weaknesses": ["<string>", ...],
  "improvement_suggestions": ["<string>", ...],
  "cleaned_interview": [
    {
      "topic": "<string topic name>",
      "summary": "<string summary of the discussion>",
      "key_points": ["<string point 1>", "<string point 2>", ...]
    },
    ...
  ],
  "final_recommendation": "<Hire | Reject | Maybe>"
}"""


class FeedbackService:
    def __init__(self):
        self.rag_service = RAGService()
        huggingface_token = settings.HUGGINGFACE_API_TOKEN
        if not huggingface_token:
            raise RuntimeError(
                "Hugging Face API token missing. Set HUGGINGFACE_API_TOKEN in your .env or environment."
            )
        self.client = InferenceClient(token=huggingface_token)

    def _build_prompt(self, transcript: str, context: str, static_context: str, interviewer_notes: str | None, interviewer_ratings: dict | None) -> str:
        prompt = f"## Evaluation Rubric & Past Feedback\n\n{static_context}\n\n"
        if context.strip():
            prompt += f"## Retrieved Ideal Answers (Only apply if relevant to the transcript)\n\n{context}\n\n"
        prompt += f"## Candidate Interview Transcript\n\n{transcript}\n\n"
        if interviewer_notes or interviewer_ratings:
            prompt += f"## Interviewer Manual Feedback (HEAVILY WEIGHT THIS)\n\n"
            if interviewer_notes:
                prompt += f"Notes: {interviewer_notes}\n"
            if interviewer_ratings:
                prompt += f"Ratings: {json.dumps(interviewer_ratings)}\n"
            prompt += "\n"
        prompt += f"## Task\n\nEvaluate this interview transcript. Return ONLY valid JSON."
        return prompt

    def _extract_json(self, text: str) -> dict | None:
        code_block = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if code_block:
            try:
                return json.loads(code_block.group(1))
            except json.JSONDecodeError:
                pass

        brace_match = re.search(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", text, re.DOTALL)
        if brace_match:
            try:
                return json.loads(brace_match.group())
            except json.JSONDecodeError:
                pass

        try:
            return json.loads(text.strip())
        except json.JSONDecodeError:
            return None

    def generate_feedback(self, transcript: str, interviewer_notes: str | None = None, interviewer_ratings: dict | None = None) -> FeedbackResponse:
        context = self.rag_service.retrieve_context(transcript)
        
        static_context_parts = []
        data_dir = Path(settings.DATA_DIR)
        for fname in ["rubric.txt", "past_feedback.txt"]:
            fpath = data_dir / fname
            if fpath.exists():
                static_context_parts.append(f"[{fname}]\n{fpath.read_text(encoding='utf-8')}")
        static_context = "\n\n".join(static_context_parts)
        
        prompt = self._build_prompt(transcript, context, static_context, interviewer_notes, interviewer_ratings)

        logger.info(f"Calling Hugging Face model ({settings.HUGGINGFACE_MODEL})...")

        max_attempts = 3
        last_error = None

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]

        for attempt in range(1, max_attempts + 1):
            try:
                completion = self.client.chat_completion(
                    model=settings.HUGGINGFACE_MODEL,
                    messages=messages,
                    max_tokens=1024,
                    temperature=0.3,
                )
                raw_text = completion.choices[0].message.content

                parsed = self._extract_json(raw_text)
                if parsed is None:
                    last_error = f"Failed to parse JSON from LLM output (attempt {attempt})"
                    logger.warning(f"{last_error}: {raw_text[:200]}")
                    continue

                feedback = FeedbackResponse(**parsed)
                logger.info("Feedback generated successfully")
                return feedback

            except Exception as e:
                last_error = f"Unexpected error: {str(e)}"
                logger.error(last_error)

        logger.error(f"All {max_attempts} attempts failed. Returning fallback response.")
        return FeedbackResponse(
            technical_score=5,
            problem_solving_score=5,
            communication_score=5,
            confidence_score=5,
            description="Unable to generate performance description due to parsing error.",
            strengths=["Unable to fully evaluate — LLM response parsing failed"],
            weaknesses=["Evaluation could not be completed accurately"],
            improvement_suggestions=["Please retry the evaluation"],
            cleaned_interview=[],
            final_recommendation="Maybe",
        )

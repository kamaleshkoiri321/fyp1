import os
import tempfile
import shutil
import asyncio
import json
import subprocess
import wave
import struct
from io import BytesIO

from fastapi import APIRouter, UploadFile, File, HTTPException, WebSocket
from fastapi.responses import Response
from loguru import logger

from app.services.whisper_service import WhisperService
from app.services.feedback_service import FeedbackService
from app.services.pdf_service import PDFService
from app.schemas.feedback import FeedbackRequest, ReportRequest

router = APIRouter(prefix="/api/v1", tags=["AI Interview"])

# Initialize services (lazy loading to avoid startup issues)
whisper_service = None
feedback_service = None
pdf_service = None

def get_whisper_service():
    global whisper_service
    if whisper_service is None:
        whisper_service = WhisperService()
    return whisper_service

def get_feedback_service():
    global feedback_service
    if feedback_service is None:
        feedback_service = FeedbackService()
    return feedback_service

def get_pdf_service():
    global pdf_service
    if pdf_service is None:
        pdf_service = PDFService()
    return pdf_service


@router.post("/transcribe")
async def transcribe_audio(file: UploadFile = File(...)):
    """Transcribe uploaded audio file using Whisper."""
    suffix = os.path.splitext(file.filename or ".wav")[1]
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            shutil.copyfileobj(file.file, tmp)
            temp_path = tmp.name

        service = get_whisper_service()
        result = service.transcribe(temp_path)
        return result
    except Exception as e:
        logger.error(f"Transcription failed: {e}")
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")
    finally:
        if "temp_path" in locals() and os.path.exists(temp_path):
            os.unlink(temp_path)


@router.post("/feedback")
async def generate_feedback(request: FeedbackRequest):
    """Generate AI interview feedback from transcript."""
    if not request.transcript.strip():
        raise HTTPException(status_code=400, detail="Transcript cannot be empty")
    try:
        service = get_feedback_service()
        feedback = service.generate_feedback(
            transcript=request.transcript,
            interviewer_notes=request.interviewer_notes,
            interviewer_ratings=request.interviewer_ratings
        )
        return feedback
    except Exception as e:
        logger.error(f"Feedback generation failed: {e}")
        raise HTTPException(
            status_code=500, detail=f"Feedback generation failed: {str(e)}"
        )


@router.post("/report")
async def generate_report(request: ReportRequest):
    """Generate a PDF report from feedback data."""
    try:
        service = get_pdf_service()
        pdf_bytes = service.generate_report(
            feedback=request.feedback,
            candidate_name=request.candidate_name,
            transcript=request.transcript,
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="interview_feedback_{request.candidate_name}.pdf"'
            },
        )
    except Exception as e:
        logger.error(f"PDF generation failed: {e}")
        raise HTTPException(
            status_code=500, detail=f"PDF generation failed: {str(e)}"
        )


def convert_audio_to_wav(input_path: str, wav_path: str) -> bool:
    """Convert audio (WebM, MP4, OGG) to WAV using PyDub."""
    try:
        from pydub import AudioSegment
        logger.info(f"Converting audio to WAV: {input_path}")
        
        # Detect format from file extension
        file_ext = os.path.splitext(input_path)[1].lower().strip('.')
        if not file_ext:
            file_ext = "webm"
        
        # Load audio file
        audio = AudioSegment.from_file(input_path, format=file_ext)
        logger.info(f"Loaded audio: {len(audio)}ms, {audio.frame_rate}Hz, {audio.channels}ch")
        
        # Resample to 16kHz (Whisper requirement)
        if audio.frame_rate != 16000:
            audio = audio.set_frame_rate(16000)
        
        # Convert to mono if stereo
        if audio.channels > 1:
            audio = audio.set_channels(1)
        
        # Export as WAV
        audio.export(wav_path, format="wav")
        
        success = os.path.exists(wav_path) and os.path.getsize(wav_path) > 0
        if success:
            logger.info(f"Conversion successful: {wav_path} ({os.path.getsize(wav_path)} bytes)")
        return success
    except Exception as e:
        logger.error(f"Audio conversion failed: {type(e).__name__}: {e}")
        return False


@router.websocket("/ws/transcribe")
async def websocket_transcribe(websocket: WebSocket):
    await websocket.accept()
    audio_buffer = BytesIO()
    last_transcribed_time = 0.0
    current_transcript = ""
    last_feedback_time = 0.0
    service = get_whisper_service()
    feedback_service = get_feedback_service()
    
    try:
        logger.info("WebSocket connection opened for transcription")
        while True:
            try:
                data = await websocket.receive_bytes()
                audio_buffer.write(data)
                logger.info(f"Received {len(data)} bytes, total buffer: {audio_buffer.tell()} bytes")
            except Exception as e:
                logger.info(f"WebSocket receive ended: {e}")
                break
            
            # Process buffer every ~100KB
            if audio_buffer.tell() > 100000:
                audio_buffer.seek(0)
                audio_bytes = audio_buffer.getvalue()
                
                with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as tmp_audio:
                    tmp_audio.write(audio_bytes)
                    tmp_audio_path = tmp_audio.name
                
                with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_wav:
                    tmp_wav_path = tmp_wav.name
                
                try:
                    # Convert to WAV
                    if convert_audio_to_wav(tmp_audio_path, tmp_wav_path):
                        logger.info(f"Transcribing: {tmp_wav_path}")
                        result = service.transcribe(tmp_wav_path)
                        new_segments = [seg for seg in result.segments if seg.start >= last_transcribed_time]
                        
                        if new_segments:
                            last_transcribed_time = new_segments[-1].end
                            new_text = " ".join([seg.text.strip() for seg in new_segments if seg.text.strip()])
                            if new_text:
                                current_transcript += (" " if current_transcript else "") + new_text
                                logger.info(f"Transcribed: {new_text}")
                                await websocket.send_json({
                                    "type": "transcription", 
                                    "segments": [seg.dict() for seg in new_segments]
                                })
                                
                                # Generate feedback every 5 seconds
                                current_time = asyncio.get_event_loop().time()
                                if current_time - last_feedback_time > 5 and current_transcript.strip():
                                    try:
                                        logger.info("Generating feedback...")
                                        feedback = feedback_service.generate_feedback(current_transcript)
                                        await websocket.send_json({
                                            "type": "feedback", 
                                            "feedback": feedback.dict()
                                        })
                                        logger.info("Feedback sent")
                                        last_feedback_time = current_time
                                    except Exception as e:
                                        logger.error(f"Feedback error: {e}")
                        else:
                            logger.info("No new transcription segments")
                    else:
                        logger.warning("Audio conversion failed")
                        
                except Exception as e:
                    logger.error(f"Transcription error: {type(e).__name__}: {e}")
                finally:
                    if os.path.exists(tmp_audio_path):
                        os.unlink(tmp_audio_path)
                    if os.path.exists(tmp_wav_path):
                        os.unlink(tmp_wav_path)
                
                # Reset buffer
                audio_buffer = BytesIO()
        
        # ── Process remaining audio buffer after recording stops ──
        remaining_size = audio_buffer.tell()
        if remaining_size > 0:
            logger.info(f"Processing remaining audio buffer: {remaining_size} bytes")
            audio_buffer.seek(0)
            audio_bytes = audio_buffer.getvalue()
            
            with tempfile.NamedTemporaryFile(delete=False, suffix=".webm") as tmp_audio:
                tmp_audio.write(audio_bytes)
                tmp_audio_path = tmp_audio.name
            
            with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp_wav:
                tmp_wav_path = tmp_wav.name
            
            try:
                if convert_audio_to_wav(tmp_audio_path, tmp_wav_path):
                    logger.info(f"Transcribing remaining audio: {tmp_wav_path}")
                    result = service.transcribe(tmp_wav_path)
                    new_segments = [seg for seg in result.segments if seg.start >= last_transcribed_time]
                    
                    if new_segments:
                        new_text = " ".join([seg.text.strip() for seg in new_segments if seg.text.strip()])
                        if new_text:
                            current_transcript += (" " if current_transcript else "") + new_text
                            logger.info(f"Final transcription: {new_text}")
                            try:
                                await websocket.send_json({
                                    "type": "transcription",
                                    "segments": [seg.dict() for seg in new_segments]
                                })
                            except Exception:
                                logger.info("WebSocket already closed, cannot send final transcription")
                    
                    # Generate final feedback
                    if current_transcript.strip():
                        try:
                            logger.info("Generating final feedback...")
                            feedback = feedback_service.generate_feedback(current_transcript)
                            await websocket.send_json({
                                "type": "feedback",
                                "feedback": feedback.dict()
                            })
                            logger.info("Final feedback sent")
                        except Exception as e:
                            logger.info(f"Could not send final feedback: {e}")
                else:
                    logger.warning("Final audio conversion failed")
            except Exception as e:
                logger.error(f"Final transcription error: {type(e).__name__}: {e}")
            finally:
                if os.path.exists(tmp_audio_path):
                    os.unlink(tmp_audio_path)
                if os.path.exists(tmp_wav_path):
                    os.unlink(tmp_wav_path)
                
    except Exception as e:
        logger.error(f"WebSocket error: {type(e).__name__}: {e}")
    finally:
        try:
            await websocket.close()
        except:
            pass
        logger.info("WebSocket connection closed")

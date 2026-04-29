# System Design & Architecture — FeedAI: Intelligent Job Portal

## 1. System Overview

FeedAI is an AI-powered interview feedback platform that automates candidate evaluation through a multi-stage ML pipeline. The system accepts interview audio recordings, transcribes them using Whisper, retrieves domain-specific evaluation context via a RAG pipeline, generates structured feedback using LLaMA 3.1, and produces downloadable PDF reports.

The platform follows a **three-tier client-server architecture**:
- **Presentation Layer** — React-based SPA (Vite) with audio recording & feedback dashboard
- **Application Layer** — FastAPI REST backend orchestrating AI services
- **AI/Data Layer** — ML models (Whisper, Sentence Transformers, LLaMA 3.1) and FAISS vector store

---

## 2. High-Level Architecture Diagram

```mermaid
graph TB
    subgraph "Presentation Layer (Frontend)"
        A["React SPA (Vite)\n• Audio Upload & Recording\n• Transcript Display & Edit\n• Feedback Dashboard\n• PDF Report Download"]
    end

    subgraph "Application Layer (Backend)"
        B["FastAPI REST API\n(Uvicorn ASGI Server)"]
        C["Whisper\nService"]
        D["Feedback\nService"]
        E["RAG\nService"]
        F["PDF\nService"]
        G["Embedding\nService"]
    end

    subgraph "AI / ML Layer"
        H["LLaMA 3.1 8B\n(Ollama Server)"]
        I["Sentence Transformers\n(all-MiniLM-L6-v2)"]
        J["faster-whisper\n(CTranslate2)"]
    end

    subgraph "Data Layer"
        K["FAISS Vector Index\n(IndexFlatL2)"]
        L["Knowledge Base\n• rubric.txt\n• ideal_answers.txt\n• past_feedback.txt"]
    end

    A -->|"HTTP REST (JSON)"| B
    B --> C
    B --> D
    B --> F
    C --> J
    D --> E
    D -->|"HTTP API"| H
    E --> G
    G --> I
    G --> K
    K -.->|"Built from"| L

    style A fill:#1a73e8,color:#fff
    style B fill:#ff6b35,color:#fff
    style H fill:#8b5cf6,color:#fff
    style K fill:#10b981,color:#fff
```

---

## 3. Data Flow Diagram

The diagram below illustrates the complete end-to-end data flow from audio input to PDF report generation.

```mermaid
sequenceDiagram
    actor User
    participant FE as React Frontend
    participant API as FastAPI Server
    participant WS as Whisper Service
    participant FS as Feedback Service
    participant RAG as RAG Service
    participant EMB as Embedding Service
    participant FAISS as FAISS Index
    participant LLM as LLaMA 3.1 (Ollama)
    participant PDF as PDF Service

    Note over User, PDF: Phase 1 — Audio Transcription
    User->>FE: Upload audio file / Record via microphone
    FE->>API: POST /api/v1/transcribe (multipart audio)
    API->>WS: transcribe(file_path)
    WS->>WS: Whisper STT (beam_size=5)
    WS-->>API: TranscriptionResponse {transcript, segments, language, duration}
    API-->>FE: JSON response
    FE->>FE: Display editable transcript

    Note over User, PDF: Phase 2 — AI Feedback Generation (RAG + LLM)
    User->>FE: Submit transcript for evaluation
    FE->>API: POST /api/v1/feedback {transcript}
    API->>FS: generate_feedback(transcript)
    FS->>RAG: retrieve_context(transcript, top_k=5)
    RAG->>EMB: search(query, top_k=5)
    EMB->>EMB: Encode transcript → vector embedding
    EMB->>FAISS: Similarity search (L2 distance)
    FAISS-->>EMB: Top-5 relevant chunks
    EMB-->>RAG: Ranked results [{text, source, distance}]
    RAG-->>FS: Formatted evaluation context
    FS->>FS: Construct prompt (System + Context + Transcript)
    FS->>LLM: POST /api/generate {model, prompt, system, options}
    LLM-->>FS: Structured JSON evaluation
    FS->>FS: Parse & validate (up to 3 retries)
    FS-->>API: FeedbackResponse (scores, strengths, weaknesses, recommendation)
    API-->>FE: JSON response
    FE->>FE: Render scores, strengths, weaknesses, suggestions

    Note over User, PDF: Phase 3 — PDF Report Generation
    User->>FE: Request PDF download
    FE->>API: POST /api/v1/report {feedback, transcript, candidate_name}
    API->>PDF: generate_report(feedback, name, transcript)
    PDF-->>API: PDF binary (A4 branded report)
    API-->>FE: application/pdf attachment
    FE->>User: Browser downloads PDF
```

---

## 4. Module Architecture

```mermaid
graph LR
    subgraph "Frontend (React + Vite)"
        direction TB
        UI["React SPA"]
    end

    subgraph "Backend (FastAPI)"
        direction TB
        MAIN["main.py\nApp Initialization + Lifespan"]

        subgraph "API Layer"
            ROUTES["routes.py\n3 REST Endpoints"]
        end

        subgraph "Configuration"
            CONFIG["config.py\nPydantic Settings"]
        end

        subgraph "Data Models"
            S1["transcription.py\nTranscriptionResponse\nTranscriptionSegment"]
            S2["feedback.py\nFeedbackRequest / FeedbackResponse\nInterviewTopic / ReportRequest"]
        end

        subgraph "Service Layer"
            SV1["WhisperService\n(Singleton)"]
            SV2["EmbeddingService\n(Singleton)"]
            SV3["RAGService"]
            SV4["FeedbackService"]
            SV5["PDFService"]
        end
    end

    UI -->|HTTP| ROUTES
    MAIN --> ROUTES
    MAIN -->|Startup| SV2
    ROUTES --> SV1 & SV4 & SV5
    SV4 --> SV3
    SV3 --> SV2
    SV1 & SV2 & SV4 --> CONFIG

    style UI fill:#1a73e8,color:#fff
    style MAIN fill:#ff6b35,color:#fff
    style ROUTES fill:#1a73e8,color:#fff
    style CONFIG fill:#6366f1,color:#fff
```

---

## 5. API Design

The backend exposes a versioned REST API under the `/api/v1` prefix.

| Endpoint | Method | Request | Response | Description |
|---|---|---|---|---|
| `/api/v1/transcribe` | POST | `multipart/form-data` (audio file) | [TranscriptionResponse](file:///d:/Final%20Year%20Project%20Development/ai_service/app/schemas/transcription.py#10-15) (JSON) | Transcribes audio using Whisper |
| `/api/v1/feedback` | POST | [FeedbackRequest](file:///d:/Final%20Year%20Project%20Development/ai_service/app/schemas/feedback.py#4-6) {transcript} | [FeedbackResponse](file:///d:/Final%20Year%20Project%20Development/ai_service/app/schemas/feedback.py#14-24) (JSON) | Generates AI evaluation via RAG + LLM |
| `/api/v1/report` | POST | [ReportRequest](file:///d:/Final%20Year%20Project%20Development/ai_service/app/schemas/feedback.py#26-30) {feedback, transcript, candidate_name} | PDF binary (`application/pdf`) | Produces downloadable feedback report |

---

## 6. RAG Pipeline Architecture

The system uses **Retrieval-Augmented Generation (RAG)** to ground LLM outputs in domain-specific evaluation criteria.

```mermaid
graph TD
    subgraph "Offline: Index Construction (Application Startup)"
        A["Knowledge Base Files\n(rubric.txt, ideal_answers.txt,\npast_feedback.txt)"] -->|Read & Split| B["Text Chunking\n(200 words, 50-word overlap)"]
        B --> C["Sentence Transformer Encoding\n(all-MiniLM-L6-v2 → 384-dim float32)"]
        C --> D["FAISS Index (IndexFlatL2)\n+ metadata.pkl"]
    end

    subgraph "Online: Per-Request Retrieval"
        E["Interview Transcript"] -->|Encode| F["Query Embedding\n(384-dim vector)"]
        F -->|L2 Similarity Search| G["FAISS Top-K Retrieval\n(k=5 most relevant chunks)"]
        G --> H["Format Context\n([Source] chunk_text)"]
        H --> I["LLM Prompt Construction\n(System Prompt + Context + Transcript)"]
        I --> J["LLaMA 3.1 8B Inference\n(temperature=0.3, max_tokens=1024)"]
        J --> K["Structured JSON Output\n(scores, feedback, recommendation)"]
    end

    D -.->|Loaded at startup| G

    style D fill:#10b981,color:#fff
    style J fill:#8b5cf6,color:#fff
    style K fill:#e36209,color:#fff
```

---

## 7. Data Schema Design

```mermaid
classDiagram
    class TranscriptionSegment {
        +float start
        +float end
        +str text
    }

    class TranscriptionResponse {
        +str transcript
        +list~TranscriptionSegment~ segments
        +str language
        +float duration
    }

    class FeedbackRequest {
        +str transcript
    }

    class InterviewTopic {
        +str topic
        +str summary
        +list~str~ key_points
    }

    class FeedbackResponse {
        +int technical_score [1-10]
        +int communication_score [1-10]
        +int confidence_score [1-10]
        +str description
        +list~str~ strengths
        +list~str~ weaknesses
        +list~str~ improvement_suggestions
        +list~InterviewTopic~ cleaned_interview
        +str final_recommendation
    }

    class ReportRequest {
        +FeedbackResponse feedback
        +str transcript
        +str candidate_name
    }

    TranscriptionResponse --> TranscriptionSegment : contains
    FeedbackResponse --> InterviewTopic : contains
    ReportRequest --> FeedbackResponse : includes
```

---

## 8. Deployment Architecture

```mermaid
graph TB
    subgraph "Client Machine"
        BROWSER["Web Browser\n(React SPA)"]
    end

    subgraph "Application Server (Docker Container)"
        UV["Uvicorn ASGI Server (:8000)"]
        FA["FastAPI Application"]
        WH["faster-whisper (CPU/int8)"]
        ST["sentence-transformers"]
        FI["FAISS (CPU)"]
        RL["ReportLab"]
        DATA["Knowledge Base + FAISS Index\n(/app/data/)"]
        UV --> FA
        FA --> WH & ST & FI & RL
        FA --> DATA
    end

    subgraph "LLM Server (Host Machine)"
        OL["Ollama Server (:11434)\nLLaMA 3.1 8B"]
    end

    BROWSER -->|"HTTP :8000"| UV
    FA -->|"HTTP :11434"| OL

    style BROWSER fill:#1a73e8,color:#fff
    style UV fill:#ff6b35,color:#fff
    style OL fill:#8b5cf6,color:#fff
```

---

## 9. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Frontend** | React 19, Vite 7 | Single-page application with audio I/O and feedback dashboard |
| **Backend Framework** | FastAPI, Uvicorn | Asynchronous REST API server |
| **Speech-to-Text** | faster-whisper (CTranslate2) | Audio transcription (Whisper base model, CPU, int8 quantization) |
| **Embeddings** | sentence-transformers (all-MiniLM-L6-v2) | Text-to-vector encoding (384 dimensions) |
| **Vector Database** | FAISS (IndexFlatL2) | Semantic similarity search on knowledge base chunks |
| **Large Language Model** | LLaMA 3.1 8B via Ollama | Structured interview evaluation and feedback generation |
| **PDF Generation** | ReportLab | Branded A4 interview feedback reports |
| **Data Validation** | Pydantic v2 | Request/response schema enforcement |
| **HTTP Client** | httpx | Communication with Ollama API |
| **Logging** | Loguru | Structured application logging |
| **Containerization** | Docker (python:3.10-slim) | Application deployment and packaging |

---

## 10. Design Patterns Used

| Pattern | Application | Benefit |
|---|---|---|
| **Singleton** | WhisperService, EmbeddingService | ML models loaded once in memory, shared across all requests |
| **RAG** | RAGService → EmbeddingService → FAISS | Grounds LLM responses in domain-specific rubrics and past feedback |
| **Retry with Fallback** | FeedbackService (3 attempts) | Handles non-deterministic LLM output with graceful degradation |
| **Layered Architecture** | API → Service → Schema → Core | Clean separation of concerns and testability |
| **Lifespan Management** | FastAPI startup event | Pre-loads FAISS index before serving any requests |
| **Repository Pattern** | data/ directory with text files | Separates domain knowledge from application logic |

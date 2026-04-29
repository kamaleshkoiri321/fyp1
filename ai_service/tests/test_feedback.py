import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import json
from app.services.feedback_service import FeedbackService
from app.schemas.feedback import FeedbackResponse
from app.services.pdf_service import PDFService

def test_feedback_refinement():
    service = FeedbackService()
    pdf_service = PDFService()
    
    # 10-minute long CSE student interview - Strong candidate performance
    transcript = """
Interviewer: Hi Kamal, thanks for joining us today. How are you doing?

Candidate: Hi, I'm doing great, thank you for having me. I'm excited to discuss the role.

Interviewer: Great. Let's dive in. Can you walk me through your experience with web development, particularly React and backend technologies?

Candidate: Absolutely. I've been working with React for the past 3 years across multiple projects. At my last internship with TechCorp, I built a dashboard application using React 18 with TypeScript. We used the modern hooks like useState, useEffect, useMemo, and custom hooks for data fetching. 

For state management, I prefer Zustand over Redux for most applications due to its simplicity and performance. However, I did implement Redux Toolkit with RTK Query for a complex e-commerce platform where we needed sophisticated caching and optimistic updates.

On the backend, I've worked extensively with Node.js and Express, building RESTful APIs and GraphQL endpoints using Apollo Server. Recently, I also containerized applications using Docker and deployed them on AWS ECS with CI/CD pipelines using GitHub Actions.

Interviewer: Impressive. Let's talk about React performance. How do you optimize React applications?

Candidate: Great question. React performance optimization follows a few key principles. First, I prevent unnecessary re-renders using React.memo for components and useCallback/useMemo for expensive computations and function references.

For example, in a recent project, we had a virtualized list of 10,000+ items. I used react-window for virtualization, which reduced render time from 2.5 seconds to 120ms. I also implemented code splitting with React.lazy and Suspense for better initial load times.

Another technique is to leverage the Profiler API to identify bottlenecks, then optimize with techniques like debounced API calls using useCallback and useEffect cleanup. For state updates, I batch them using useTransition in React 18 to keep the UI responsive.

Interviewer: Nice depth there. Can you explain the Virtual DOM and why React uses it?

Candidate: The Virtual DOM is a lightweight JavaScript representation of the actual DOM. When state changes, React creates a new Virtual DOM tree, compares it with the previous one through a process called reconciliation, and only updates the real DOM with the minimal set of changes.

This is efficient because direct DOM manipulation is expensive - each operation triggers reflows and repaints. The reconciliation algorithm uses heuristics like keys for lists and component identity to achieve O(n) complexity instead of O(n³) or worse.

A practical example: when rendering a list of 100 items where only one changes, React identifies that single diff and updates just that DOM node, rather than re-rendering everything.

Interviewer: Solid explanation. Now, let's talk system design. How would you design a URL shortener like bit.ly?

Candidate: I'd approach this with a typical system design framework. First, functional requirements: shorten URLs, redirect to original, custom aliases, analytics. Non-functional: high availability, low latency, handle 100M URLs/day.

**Architecture:**
- API layer: REST endpoints (/shorten, /:id) behind a load balancer
- Key generation: Base62 encoding of incremental counter (62^7 = 3.5T combinations)
- Storage: Redis for hot URLs (99% hits), Cassandra for persistence (high write throughput)
- CDN edge locations for redirects to minimize latency

**Data model:**
url_id (bigint) -> {original_url, custom_alias, created_at, click_count}
**Scaling:** Horizontal scaling with consistent hashing, rate limiting, caching layer.

Edge cases I'd handle include collision detection, analytics aggregation with Kafka streams, and abuse prevention with IP blacklisting.

Interviewer: Good structure. One coding question: Given an array of integers, find the two numbers that add up to a specific target. Can you write the solution?

Candidate: Sure, the classic Two Sum problem. Time complexity matters here - the naive O(n^2) won't scale.

I'd use a HashMap approach:
```javascript
function twoSum(nums, target) {
    const map = new Map();
    for (let i = 0; i < nums.length; i++) {
        const complement = target - nums[i];
        if (map.has(complement)) {
            return [map.get(complement), i];
        }
        map.set(nums[i], i);
    }
    return [];
}
```

This runs in O(n) time, O(n) space. The key insight is storing seen numbers and their indices, checking for the complement before adding the current number to avoid using the same element twice.

Interviewer: Perfect. Follow-up: What if we need to find all unique triplets that sum to target?

Candidate: That's the 3Sum problem. I'd first sort the array O(n log n), then use two pointers for each element:

```javascript
function threeSum(nums, target) {
    nums.sort((a,b) => a-b);
    const result = [];
    
    for (let i = 0; i < nums.length - 2; i++) {
        if (i > 0 && nums[i] === nums[i-1]) continue; // Skip duplicates
        
        let left = i + 1, right = nums.length - 1;
        while (left < right) {
            const sum = nums[i] + nums[left] + nums[right];
            if (sum === target) {
                result.push([nums[i], nums[left], nums[right]]);
                while (left < right && nums[left] === nums[left+1]) left++;
                while (left < right && nums[right] === nums[right-1]) right--;
                left++; right--;
            } else if (sum < target) left++;
            else right--;
        }
    }
    return result;
}
```

Time complexity O(n^2), which is optimal for this problem.

Interviewer: Excellent. Last question: How do you stay updated with frontend trends?

Candidate: I follow a structured approach. I read newsletters like JavaScript Weekly and React Status. For deep dives, I study source code on GitHub - recently I traced React's fiber reconciler. I also build side projects like a real-time chat app with WebSockets and Tauri for desktop apps. Conferences like React Conf and books like "Road to React" keep me current.

Interviewer: Fantastic. Any questions for us?

Candidate: Yes, two questions. First, what's the team's approach to component libraries - do you use Design System or Headless UI patterns? Second, how does the team handle browser compatibility, especially with new CSS features like container queries?

Interviewer: Great questions. We use a custom design system with Tailwind and prioritize progressive enhancement. We'll follow up soon.

Candidate: Thank you for your time. I look forward to hearing from you.
"""
    
    print("Testing feedback generation...")
    try:
        feedback = service.generate_feedback(transcript)
        print("Feedback generated successfully.")
        
        # Verify fields
        print(f"Technical Score: {feedback.technical_score}")
        print(f"Description: {feedback.description}")
        print(f"Topics discussed: {[t.topic for t in feedback.cleaned_interview]}")
        
        assert feedback.description != ""
        assert len(feedback.cleaned_interview) > 0
        
        # Verify JSON serialization
        json_data = feedback.model_dump_json()
        print("JSON Serialization OK.")
        
        # Verify PDF generation
        print("Testing PDF generation...")
        pdf_bytes = pdf_service.generate_report(
            feedback=feedback,
            candidate_name="Kamal Koiri",
            transcript=transcript
        )
        with open("test_report.pdf", "wb") as f:
            f.write(pdf_bytes)
        print("PDF report saved to test_report.pdf")
        
        return True
    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    test_feedback_refinement()

"""Independent A2A v0.3 service: official SDK agent card and message/send."""
import asyncio
import json
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.apps import A2AStarletteApplication
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCard, AgentCapabilities, AgentSkill
from a2a.utils import new_agent_text_message
from app.config import get_settings
from app.crew import draft
from app.rag.retriever import retrieve_for_category


def solve(data):
    result = retrieve_for_category(data["question"], data["category"])
    passages = result["passages"]
    if not result["sufficient_evidence"]:
        return {"answer": "No sufficiently relevant documented policy was found.",
                "supported": False, "passages": passages}
    result = draft(data["question"], passages)
    return {**result.model_dump(), "passages": passages}


class PolicyExecutor(AgentExecutor):
    async def execute(self, context: RequestContext, event_queue: EventQueue):
        data = json.loads(context.get_user_input())
        answer = await asyncio.to_thread(solve, data)
        await event_queue.enqueue_event(new_agent_text_message(json.dumps(answer, ensure_ascii=False)))

    async def cancel(self, context: RequestContext, event_queue: EventQueue):
        raise NotImplementedError("This non-streaming agent does not support cancellation")


card = AgentCard(
    name="Campus Policy Specialist",
    description="Retrieves independent campus policy evidence and drafts cited responses",
    url=get_settings().specialist_a2a_url,
    version="1.0.0",
    default_input_modes=["text"],
    default_output_modes=["text"],
    capabilities=AgentCapabilities(streaming=False),
    skills=[AgentSkill(id="policy-rag", name="Policy analysis",
                       description="Local document retrieval and cited answers",
                       tags=["campus", "rag"], examples=["What is the library overdue fine?"])],
)
handler = DefaultRequestHandler(agent_executor=PolicyExecutor(), task_store=InMemoryTaskStore())
app = A2AStarletteApplication(agent_card=card, http_handler=handler).build()

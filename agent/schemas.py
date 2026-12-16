from typing import Literal

from pydantic import BaseModel, Field


class Answer(BaseModel):
    """The agent's structured final reply for each turn."""
    reply: str = Field(description="What to say to the customer.")
    conversation_done: bool = Field(description="True when the request is fully handled.")
    action_taken: Literal["none", "refund", "cancel", "plan_change", "human_review"] = Field(
        description="The main side effect performed in this turn. 'cancel' if cancelled with no refund; "
                    "'refund' if a refund ticket was filed; 'human_review' if sent for review.")


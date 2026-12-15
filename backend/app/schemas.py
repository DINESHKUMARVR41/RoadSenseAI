from pydantic import BaseModel, Field
from typing import List, Optional
class CalibrationIn(BaseModel):
 image_points: List[List[float]] = Field(min_length=4)
 world_points: List[List[float]] = Field(min_length=4)
class CompareIn(BaseModel):
 baseline_analysis_id: str
 followup_analysis_id: str
class BudgetIn(BaseModel):
 budget: float = Field(ge=0)
 costs: Optional[dict[str,float]] = None
 weights: Optional[dict[str,float]] = None

from pydantic import BaseModel, Field, ConfigDict
from typing import Optional


class FraudInferenceRequest(BaseModel):
    transaction_id: str
    amount: float = Field(ge=0)
    merchant: str
    mcc: Optional[int] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    device_id: str
    card_id: str
    timestamp: str


class FraudInferenceResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, alias_generator=lambda x: ''.join(
        word if i == 0 else word.capitalize()
        for i, word in enumerate(x.split('_'))
    ))
    
    fraud_probability: float = Field(alias='fraudProbability')
    is_fraud: bool = Field(alias='isFraud')
    risk_reasons: list[str] = Field(alias='riskReasons')


class FaceVerificationRequest(BaseModel):
    probe_image_base64: str
    reference_image_base64: str


class FaceVerificationResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, alias_generator=lambda x: ''.join(
        word if i == 0 else word.capitalize()
        for i, word in enumerate(x.split('_'))
    ))
    
    verified: bool
    similarity_score: float = Field(alias='similarityScore')
    threshold: float

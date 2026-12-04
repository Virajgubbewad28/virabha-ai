from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class PersonaMode(str, Enum):
    SWING_TRADER = "swing_trader"
    LONG_TERM_INVESTOR = "long_term_investor"


class AnalyzeRequest(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=30, examples=["RELIANCE", "TCS", "SUNPHARMA"])
    capital_inr: float = Field(default=100000.0, gt=0)
    risk_pct: float = Field(default=1.5, gt=0, le=10.0)
    persona: PersonaMode = Field(default=PersonaMode.SWING_TRADER)
    enable_3h_heikin_ashi: bool = Field(
        default=False,
        description="Optional Upstox V3 3-Hour Heikin Ashi Setup D toggle (Video 10)",
    )
    include_sector_nav: bool = Field(default=True)
    user_question: Optional[str] = Field(default=None)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1500)
    capital_inr: float = Field(default=100000.0, gt=0)
    risk_pct: float = Field(default=1.5, gt=0, le=10.0)
    persona: PersonaMode = Field(default=PersonaMode.SWING_TRADER)
    enable_3h_heikin_ashi: bool = Field(default=False)


class Gate1StageResult(BaseModel):
    stage: str
    weekly_close: float
    sma_30w: float
    sma_30w_slope_pct: float
    hard_reject_swing: bool
    reason: str


class Gate2StrengthResult(BaseModel):
    nifty_regime_55d: str
    stock_return_55d_pct: float
    nifty_return_55d_pct: float
    rs_55d_pct: float
    rs_123d_pct: float
    distance_from_52w_high_pct: float
    near_52w_high_leader: bool
    mtf_golden_alignment: bool  # 50 SMA > 200 SMA & both sloping up
    sector_name: Optional[str] = None
    sector_nav_return_3m_pct: Optional[float] = None
    stock_vs_sector_nav_3m_pct: Optional[float] = None
    passed: bool


class SetupSignal(BaseModel):
    setup_id: str
    name: str
    source_rule: str
    triggered: bool
    status: str  # TRIGGERED | WATCHLIST | BLOCKED | INACTIVE
    entry_price: Optional[float] = None
    stop_loss: Optional[float] = None
    notes: str


class Gate3SetupsResult(BaseModel):
    sma_20: float
    sma_44: float
    sma_50: float
    sma_200: float
    ema_21: float
    rsi_14: float
    atr_14: float
    supertrend_value: float
    supertrend_bullish: bool
    kill_switch_above_20sma: bool
    setups: List[SetupSignal]
    active_primary_setup: Optional[str] = None
    confluence_score: int  # 0-100 deterministic ML/quant regime score
    market_regime: str


class Gate4PositionPlan(BaseModel):
    capital_inr: float
    requested_risk_pct: float
    applied_risk_pct: float
    risk_capped_warning: Optional[str] = None
    entry_price: float
    stop_loss: float
    risk_per_share: float
    risk_pct_from_entry: float
    quantity: int
    capital_deployed_inr: float
    actual_risk_inr: float
    target_1_2: float
    target_1_3: float
    target_1_5_optional: Optional[float] = None
    trailing_method: str


class ChartCandle(BaseModel):
    time: str
    open: float
    high: float
    low: float
    close: float
    volume: float
    sma20: Optional[float] = None
    sma44: Optional[float] = None
    sma200: Optional[float] = None
    supertrend: Optional[float] = None


class SwingAnalysisPayload(BaseModel):
    symbol: str
    data_source: str
    as_of_date: str
    last_close: float
    verdict: str  # HIGH_CONVICTION_SWING | WATCHLIST_PULLBACK | REJECT_STAGE_4 | AVOID_WEAK_CONFLUENCE | INVESTOR_ACCUMULATION_ZONE
    gate1_stage: Gate1StageResult
    gate2_strength: Gate2StrengthResult
    gate3_setups: Gate3SetupsResult
    gate4_position_plan: Gate4PositionPlan
    gate5_checklist: List[str]
    fundamentals: Dict[str, Any] = Field(default_factory=dict)
    recent_news: List[Dict[str, Any]] = Field(default_factory=list)
    nse_mcp_context: Dict[str, Any] = Field(default_factory=dict)
    ml_prediction: Dict[str, Any] = Field(default_factory=dict)
    chart_series: List[ChartCandle] = Field(default_factory=list)


class AnalyzeResponse(BaseModel):
    analysis: SwingAnalysisPayload
    ai_narrative: str
    llm_provider: str
    citations: List[str]


class BehavioralChecklist(BaseModel):
    trend_rising_confirmed: bool
    setup_validated: bool
    emotionally_calm: bool
    independent_analysis_not_tip: bool
    stop_loss_predefined: bool
    loss_financially_acceptable: bool


class DispatchRequest(BaseModel):
    symbol: str
    verdict: str
    entry_price: float
    stop_loss: float
    target_1_2: float
    target_1_3: float
    quantity: int
    actual_risk_inr: float
    setup_name: str
    persona: PersonaMode
    checklist: BehavioralChecklist
    send_telegram: bool = True
    send_n8n: bool = True
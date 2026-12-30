"""Claude를 부르는 공용 함수. AI 기능은 모두 call_claude를 쓴다."""

import os
import time
from dataclasses import dataclass
from typing import Literal

import anthropic
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session

from app.models import AiCall, User
from app.services.masking import mask

DEFAULT_MODEL = "claude-haiku-5-5"
TIMEOUT_SECONDS = 30
MAX_TOKENS = 16000
# ai_calls의 TEXT 컬럼에 들어가는 길이 (한 글자가 최대 4바이트)
MAX_LOG_LENGTH = 16000


class AiUnavailable(Exception):
    """AI를 쓸 수 없다. main.py가 503 AI_UNAVAILABLE로 바꾼다."""


@dataclass
class AiResult[T: BaseModel]:
    data: T  # 정한 모양으로 받은 답
    log: AiCall  # 호출 기록. 가드레일 대응(guardrail_action)을 적을 때 쓴다


def get_client() -> anthropic.Anthropic:
    # 다시 시도하면 30초를 넘길 수 있어 한 번만 부른다
    return anthropic.Anthropic(timeout=TIMEOUT_SECONDS, max_retries=0)


def call_claude[T: BaseModel](
    db: Session,
    user: User,
    *,
    feature: str,
    system: str,
    content: str,
    output: type[T],
    effort: Literal["low", "medium", "high"] = "low",
    timeout: float = TIMEOUT_SECONDS,
) -> AiResult[T]:
    """Claude를 부르고 output 모양의 답을 돌려준다. 실패하면 AiUnavailable을 낸다.

    system에는 지시를, content에는 사용자 글과 문서를 넣는다.
    한 요청에서 여러 번 부를 때는 timeout에 남은 시간(초)을 넣는다.
    성공과 실패를 모두 가려서 기록하고 commit하므로, 다른 저장을 하기 전에 부른다.
    """
    model = os.environ.get("CLAUDE_MODEL") or DEFAULT_MODEL
    log = AiCall(user_id=user.user_id, feature=feature, model=model, success=False)
    started = time.monotonic()
    data = None

    if not os.environ.get("ANTHROPIC_API_KEY"):
        log.error_type = "no_api_key"
    elif timeout <= 0:
        log.error_type = "timeout"  # 앞의 호출이 시간을 다 썼다
    else:
        try:
            response = get_client().beta.messages.create(
                model=model,
                timeout=timeout,
                max_tokens=MAX_TOKENS,
                system=system,
                messages=[{"role": "user", "content": content}],
                output_config={
                    "effort": effort,
                    "format": {
                        "type": "json_schema",
                        "schema": anthropic.transform_schema(output),
                    },
                },
                # 안전 필터가 정상 요청을 거절하면 다른 모델이 이어서 답한다.
                # Haiku는 이어받을 모델이 없어 실패(refusal)로 안내한다
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
            log.model = response.model or model
            log.input_tokens = response.usage.input_tokens
            log.output_tokens = response.usage.output_tokens
            if response.stop_reason == "end_turn":
                text = "".join(b.text for b in response.content if b.type == "text")
                data = output.model_validate_json(text)
            else:
                log.error_type = response.stop_reason
        except ValidationError:
            log.error_type = "invalid_output"
        except anthropic.APITimeoutError:
            log.error_type = "timeout"
        except anthropic.RateLimitError:
            log.error_type = "rate_limit"
        except anthropic.APIStatusError as error:
            log.error_type = f"http_{error.status_code}"
        except anthropic.APIConnectionError:
            log.error_type = "connection"
        except (anthropic.APIError, AttributeError, TypeError, ValueError) as error:
            # 200인데 Claude의 답이 아닌 경우 등. 오류 문구에는 원문이 있을 수 있어
            # 종류만 남긴다
            log.error_type = f"unexpected_{type(error).__name__}"[:50]

    log.latency_ms = int((time.monotonic() - started) * 1000)
    log.prompt_masked = mask(db, f"{system}\n\n{content}")[:MAX_LOG_LENGTH]
    if data is not None:
        log.success = True
        log.response_masked = mask(db, data.model_dump_json())[:MAX_LOG_LENGTH]
    db.add(log)
    db.commit()

    if data is None:
        raise AiUnavailable(log.error_type)
    return AiResult(data=data, log=log)

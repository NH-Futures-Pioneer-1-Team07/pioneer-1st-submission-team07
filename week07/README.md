# 7주차 · 삼성전자 대체지표 결합 동적 헤지 — 미싱링커

| 항목 | 내용 |
| --- | --- |
| 팀 | TEAM07 미싱링커(Missing Linker) : 양민수, 이한용 |
| 과제 기간 | 2026-11-28 ~ 2026-12-04 |
| 주제 | 가격 기반 기본 헤지에 글로벌 뉴스·Fed FOMC 대체지표 경보를 결합한 삼성전자 동적 헤지 |
| 대상 상품 | 삼성전자 현물 `005930` 보유 + 삼성전자 개별주식선물 최근월물 매도 |
| 의사결정 주기 | 거래일 1회 · `08:00 KST` 헤지비율 결정 → `09:05 KST` 리밸런싱 |
| 진행 현황 | 최종 설계 확정 및 리뷰 완료 · 확정 신호 계산·GDELT 수집기 구현 및 단위 테스트 57건 통과 |
| 코드 저장소 | [pioneer-1st-code-team07 week7 브랜치](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/tree/week7) · 기준 커밋 [`7511b7d`](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/tree/7511b7d514e1719872a4734c5aa372313031c013) |
| 설계 기준 문서 | [삼성전자 동적 헤지 전략 설계 합의서](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/docs/strategies/week07_samsung_dynamic_hedge.md) |
| 작성일 | 2026-12-03 KST |

## 구성 및 코드 위치

| 경로 | 내용 |
| --- | --- |
| [README.md](README.md) | 7주차 주제·설계·구현 현황 보고서 |
| [docs/strategies/week07_samsung_dynamic_hedge.md](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/docs/strategies/week07_samsung_dynamic_hedge.md) | 최종 신호 공식·결합 구조와 설계 합의 근거 |
| [backend/alt_hedge/config.yaml](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/config.yaml) | 확정 설계 기준 파라미터 설정 파일 |
| [backend/alt_hedge/db.py](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/db.py) | SQLite 단일 저장소 및 테이블 스키마 |
| [backend/alt_hedge/signals.py](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/signals.py) | 확정 신호 계산 (`h_mkt`, `h_gdelt`, `h_cb`, Noisy-OR, `max`) |
| [backend/alt_hedge/collect/gdelt.py](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/collect/gdelt.py) | GDELT DOC 2.0 7일 청크 수집·백오프·역순 백필·일별 집계 |
| [backend/alt_hedge/tests/test_gdelt.py](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/tests/test_gdelt.py) | GDELT 수집·집계·역순 백필 단위 테스트 26건 |
| [backend/alt_hedge/tests/test_signals.py](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/tests/test_signals.py) | 시차·게이트·LM 집계·감쇠·결합 규칙 단위 테스트 31건 |

---

## 1. 주제와 선정 배경

우리 팀명 **Missing Linker**에는 가격 신호만으로는 다 담지 못하는 **시장의 심리와 분위기**를 전략에 연결하고 싶다는 문제의식이 담겨 있다. 기존 기술적 지표와 실제 시장의 움직임 사이에서 빠져 있는 고리(Missing Link)가 바로 그것이라고 봤기 때문이다. 중간발표(3~6주차)에서는 그 첫 시도로 미국 국채선물(ZN) 전략에 **VIX**를 연결해, 주식시장 불안도에 따라 일일 진입 한도를 조절했다.

최종 프로젝트로 확장하기에 앞서, 근본적인 질문부터 다시 던졌다. “**선물의 본분은 무엇인가**?”  
2~6주차에는 선물로 시장 방향을 예측해 수익을 추구하는 전략에 집중했다. 그러나 파생상품인 선물이 본래 존재하는 목적은 보유 자산의 하방 위험을 방어하는 **위험관리**(헤지)에 있다. 그래서 최종 프로젝트에서는 현물 자산을 계속 보유하려는 투자자 입장에서, 다음 질문에 답하기로 했다.

> “**오늘 보유 자산을 보호하기 위한 최적의 헤지비율은 몇 퍼센트인가**?”

가장 표준적인 출발점은 전일 종가로 추정한 변동성에 맞춰 헤지비율을 조절하는 변동성 타게팅(`h_mkt`)이다. 다만 과거 수익률과 변동성에만 의존하는 헤지는 구조적으로 **주가가 이미 한 차례 크게 흔들린 뒤에야 반응하는 사후성**을 피하기 어렵다고 판단했다. 이번 최종 프로젝트에서 기본 헤지에서 개선하고자 한 새로운 '미싱링크'로는 **글로벌 뉴스**(GDELT)와 **미국 연준(Fed) FOMC 성명서**를 선정했다. 두 원천에서 시장의 불안과 정책 기조 변화를 정량화한 **대체지표**(`h_alt`)를 기본 방어선 위에 얹어, 장전(`08:00 KST`) 시점에 위험 경보가 울리면 보호 비중을 한발 먼저 높이는 구조를 설계했다.

백테스트 구간의 대체지표는 LLM 채점 대신 **비-LLM 정량 규칙**으로 통일했다. 과거 시점의 문서를 현재 LLM으로 채점하면 사전학습된 미래 시장 결과가 반영돼 백테스트가 오염될 수 있기 때문이다. 각 시점에 실제로 공개돼 있던 뉴스·성명서와 2022년 이전에 공개된 Loughran-McDonald(LM) 금융 사전만 사용해 과거 신호를 오염 없이 재현하도록 설계했다. 다만 미래정보 오염 우려가 없는 **실제 라이브 운용 단계에서는 문맥과 정책 뉘앙스를 더 정교하게 읽을 수 있는 LLM 채점을 도입하는 방안도 함께 검토 중**이다.

8주차에는 무헤지 및 가격 기반 기본 헤지(`h_mkt`)와 비교해 **최대낙폭(MDD)과 하방 위험이 얼마나 줄었는지, 그리고 그 대가로 상승장에서 얼마의 수익을 포기했는지**를 거래비용 차감 후 기준으로 검증할 계획이다. 데이터 수집 범위는 약 5년(`2021-12 ~ 2026-11`)이며, 실제 표본 외 검증 구간은 약 2년이다.

| 구분 | 기간 | 역할 |
| --- | --- | --- |
| 예열 | `2021-12 ~ 2022-12` | 2023년 첫 거래일부터 당일 이전 252거래일 백분위 기준 확보 |
| 학습 | `2023-01 ~ 2024-12` | 목표변동성 고정 및 FOMC 변화량 분포·스케일링 상한 점검 |
| 검증 | `2025-01 ~ 2026-11` | 학습 규칙을 그대로 동결해 약 2년간 헤지 효과와 기회비용 평가 |

---

## 2. 대상 상품과 전략

삼성전자 현물(`005930`)을 보유한 상태에서 **삼성전자 개별주식선물 최근월물**을 매도해 하방 위험을 방어한다. 계약당 거래승수는 10주이며, 매 거래일 `08:00 KST`에 목표 헤지비율을 확정한 뒤 장 개시 이후 `09:05 KST`에 선물 보유 계약 수를 조정한다. 헤지 비중을 높이면 하락 손실을 상쇄할 수 있는 반면, 주가가 오를 때는 선물 매도 손실만큼 상승 수익 일부를 보험료로 포기하게 된다.

전략의 작동 원리는 다음과 같다.
1. **기본 방어선**(`h_mkt`): 전일까지의 주가 변동성이 평소 기준(학습기간 목표변동성)을 넘어서면 그 초과 폭만큼 기본 헤지를 건다.
2. **글로벌 뉴스 경보**(`h_gdelt`): 기사 분위기가 최근 1년 중 최악권(상위 25%)에 들었을 때만 경보를 켜고, 기사량 비중에 비례해 강도를 높인다. 호재성 뉴스 폭주로 인한 불필요한 헤지를 원천 차단하기 위한 장치다.
3. **정책 경보**(`h_cb`): 새벽 FOMC 성명서에서 부정·불확실성 표현 비율이 직전 회의보다 높아지면 경보를 켜고, 충격이 시장에 소화되는 속도에 맞춰 5거래일 반감기로 서서히 줄인다.
4. **최종 결합**(`h`): 뉴스와 FOMC 경보는 먼저 적용된 헤지 이후 **남아 있는 노출에만 추가 보호를 얹는 방식**(Noisy-OR)으로 합치고, 최종 헤지비율은 가격 기반 기본 방어선(`h_mkt`) 이상을 유지한다.

### 2.1 확정 신호 공식

아래 모든 공식은 `0 ~ 1`(0% ~ 100%) 헤지비율 척도로 산출되며, `clip(x, 0, 1)`은 값을 0과 1 사이로 제한한다.

#### ① 시장 기본 헤지 `h_mkt` (RiskMetrics EWMA 변동성 타게팅)
주관적 튜닝을 배제하기 위해 일별 변동성 실무 표준인 EWMA(`lambda = 0.94`)와 학습기간 무헤지 연율화 표준편차를 사용한다. 거래일 `t`의 판단에는 전일 종가까지만 반영한다.

```text
r[t]         = log(close[t] / close[t-1])
v[t-1]       = 0.94 × v[t-2] + 0.06 × r[t-1]^2
sigma[t-1]   = sqrt(252 × v[t-1])
sigma_target = sqrt(252) × stdev(2023~2024년 삼성전자 일수익률 전체)
h_mkt[t]     = clip(1 - sigma_target / sigma[t-1], 0, 1)
```

#### ② 글로벌 뉴스 경보 `h_gdelt` (GDELT DOC 2.0)
구간 내 삼성전자 기사 수(`cnt`), 전체 기사 수(`nrm`), 기사 수 가중 평균 톤(`tone`)을 집계한 뒤, **당일을 제외한 직전 252거래일** 기준 백분위 `p_T`, `p_V`를 구한다.

```text
cnt     = sum(value_i)
nrm     = sum(norm_i)
tone    = sum(tone_i × value_i) / cnt       # cnt == 0이면 결측
lvr     = log((cnt + 1) / nrm)
p_T     = pct_252(-tone)                    # 톤 결측 시 중립(0.5) 처리
p_V     = pct_252(lvr)
h_gdelt = (max(0, p_T - 0.75) / 0.25) × p_V
```

#### ③ 중앙은행 정책 경보 `h_cb` (Fed FOMC 성명서)
2022년 이전 공개된 LM 사전의 `Negative ∪ Uncertainty` 단어(범주 중복 제거, 본문 반복 출현은 횟수대로 집계) 비율이 직전 성명서보다 늘어난 폭만 반영한다. 발표 이후 처음 도래하는 KRX 거래일 `08:00`을 `age = 0`으로 두고 5거래일 반감기로 감쇠한다.

```text
LM_rate(t) = 본문 내 LM Negative∪Uncertainty 단어 총 출현 횟수 / 전체 단어 수
delta_LM   = max(0, LM_rate(이번 FOMC) - LM_rate(직전 FOMC))
cap        = 0.02                           # 초기값 2%p (학습기간 분포 점검 후 조정 가능)
h_cb       = clip(delta_LM / cap, 0, 1) × 0.5 ^ (age / 5)
```

#### ④ 대체지표 결합 및 최종 헤지비율
별도의 결합 가중치를 두지 않고, Noisy-OR로 두 경보를 합친 뒤 기본 방어선과 비교해 큰 값을 채택한다.

```text
h_alt = h_gdelt + (1 - h_gdelt) × h_cb      # 잔여 노출 (1 - h_gdelt)에 h_cb 추가 방어
h     = max(h_mkt, h_alt)                   # 기본 방어선 유지 + 상향 경보
```

### 2.2 주요 설계 결정 요약

| 항목 | 확정 내용 | 핵심 근거 |
| --- | --- | --- |
| 기본 방어선 | EWMA `0.94` + 학습기간 무헤지 표준편차 | 주관 개입 없는 실무·학계 표준 벤치마크 |
| 뉴스 경보 | `0.75` 톤 게이트 × `p_V` | 대형 호재 기사 폭주 오탐 차단, 파라미터 1개 최소화 |
| 중앙은행 대상 | 미국 Fed FOMC 영문 원문 단일 | 한국은행은 장중 발표 후행성 및 영문 게시 시차 문제로 제외 |
| 문서 정량화 | 백테스트: 2022 이전 LM 사전 `delta_LM` | 사전학습 오염 차단, 5거래일 반감기로 오경보 하한선 제거 *(실전 운용 시 LLM 채점 도입 검토)* |
| 결합 규칙 | Noisy-OR + `max` | 단독 경보 희석 없음, 동시 경보 시너지 반영, 가중치 0개 |
| 체결·비용 규칙 | 8주차 초 확정 예정 | 계약 수 정수화·롤오버·갭 손익 분리 귀속 기준 일괄 확정 |

세부 근거와 검토 과정은 [최종 설계 합의서](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/docs/strategies/week07_samsung_dynamic_hedge.md)에 정리했다.

---

## 3. 설계 — 구조·사용 API

아래 흐름도는 확정 설계 기준의 데이터 수집·신호 계산·주문 구조를 보여준다. 외부 API별 실제 연동 상태는 하단 표에 구분해 표시했다.

```mermaid
flowchart LR
    PRICE["삼성전자 전일 종가"] --> EWMA["EWMA 0.94 · 목표변동성"]
    EWMA --> MKT["h_mkt"]
    GDELT["GDELT 기사 수 · 전체 기사 수 · 톤"] --> PCT["직전 252거래일 p_T · p_V"]
    PCT --> GD["h_gdelt: 0.75 게이트 × p_V"]
    FOMC["Fed FOMC 영문 원문"] --> LM["LM delta_LM · 5거래일 반감기"]
    LM --> CB["h_cb"]
    GD --> ALT["h_alt: Noisy-OR"]
    CB --> ALT
    MKT --> FINAL["08:00 h = max(h_mkt, h_alt)"]
    ALT --> FINAL
    FINAL --> ORDER["09:05 삼성전자 주식선물 리밸런싱"]
```

**일별 정보 반영 흐름**(KST): 전일 15:30 현물 종가 확정 → 당일 03~04시 Fed FOMC 발표 → 07:00 GDELT 집계 마감 → 08:00 최종 헤지비율 결정 → 09:05 선물 주문. FOMC는 발표가 있는 날 갱신되며, 임시회의나 한국 휴장일이 겹치면 발표 이후 처음 열리는 KRX 거래일에 반영한다.

| 사용처 | 인터페이스·데이터 | 역할 | 구현 상태 |
| --- | --- | --- | --- |
| GDELT | DOC 2.0 API (`timelinevolraw`, `timelinetone`) | `"samsung electronics"` 시간별 기사 수·전체 기사 수·평균 톤 수집 | **수집기 구현 완료** |
| Fed | 공식 웹·RSS FOMC 성명서 | 영문 원문 및 발표 시각 수집 | **연동 예정** (8주차) |
| KRX | Open API 일별 시세 | 삼성전자 현물·개별주식선물 시가·종가 수집 | **연동 예정** (8주차) |
| NH선물 | 국내 REST API | 선물 주문·잔고·주문가능수량·증거금 조회 | **연동 예정** (8주차) |

GDELT는 영문 구문 `"samsung electronics"` 단일 쿼리로 조회한다(원문 언어 필터를 걸지 않아 기계번역된 한국어 기사도 함께 집계된다). 7일 청크마다 두 모드를 순차 요청해 1시간 단위 원본 JSON과 SQLite에 저장하고, 직전 KRX 거래일 컷오프 이후부터 당일 `07:00`까지 합산한다. 전체 백필에 앞서 `2022·2024·2026` 각 1주 샘플로 시간봉 라벨과 `norm` 누락 여부를 확인하며, 시간봉이 시작 시각 기준이면 컷오프 봉을 제외하도록 보수적으로 절단한다.

프로그램은 수집 계층(`collect/`), 저장 계층(`db.py`), 신호 계층(`signals.py`), 실행·백테스트 계층(8주차 구현)으로 나뉜다. 모든 원시 데이터와 일별 신호는 SQLite 단일 파일에 저장해 계산 규칙을 검증하거나 수정할 때 재수집 비용을 없앴다. 전체 테이블 구조는 [db.py](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/db.py)에서 확인할 수 있다.

---

## 4. 진행 상황 — 된 것 / 남은 것

### 4.1 된 것 (7주차)
- **전략 설계 확정 및 리뷰 완료**: `h_mkt`, `h_gdelt`, `h_cb`, Noisy-OR 및 `max` 결합 규칙을 확정하고 [최종 설계 합의서](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/docs/strategies/week07_samsung_dynamic_hedge.md)로 정리했다.
- **확정 신호·설정·DB 스키마 코드 반영**:
  - [signals.py](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/signals.py): 당일 제외 직전 252거래일 백분위(`rolling_pct_prior`), 전일 시차 EWMA 변동성 타게팅(`compute_h_mkt`), `0.75` 게이트 뉴스 경보(`compute_h_gdelt`), LM 사전 출현 비율 집계(`score_lm_document`) 및 5거래일 반감기(`compute_h_cb`), Noisy-OR·`max` 결합 함수 구현 완료.
  - [config.yaml](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/config.yaml) · [db.py](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/db.py): 최종 확정 파라미터(`08:00` 마감, `2021-12-01` 역순 백필, 비-LLM 설정)와 정리된 SQLite 테이블(`market_daily`, `futures_daily`, `gdelt_hourly`, `gdelt_chunks`, `fomc_docs`, `signals_daily`, `orders`) 반영 완료.
- **GDELT 수집기 및 단위 테스트 57건 통과**:
  - [gdelt.py](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/collect/gdelt.py): 7일 청크 요청, HTTP 429·비-JSON 백오프 재시도, 원본 JSON 및 SQLite 저장·이어받기, 최신→과거 역순 백필, KRX 거래일 구간 집계 및 `h_gdelt` 산출 구현 완료.
  - 외부 API 호출 없이 모의 응답으로 작성한 단위 테스트 **57건 전부 통과** ([test_gdelt.py](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/tests/test_gdelt.py) 26건, [test_signals.py](https://github.com/NH-Futures-Pioneer-1-Team07/pioneer-1st-code-team07/blob/week7/backend/alt_hedge/tests/test_signals.py) 31건).

**단위 테스트 실행 방법** (`pioneer-1st-code-team07`의 `week7` 브랜치 기준, 기존 `uv` 환경과 독립 실행):

```powershell
cd backend
python -m pip install -r alt_hedge/requirements.txt
$env:PYTHONPATH = "."; python -m pytest alt_hedge/tests -v
```

### 4.2 남은 것 (8주차)
- **외부 데이터 수집기 추가 및 5년 백필**: Fed FOMC 성명서 수집기·LM 사전 로더 및 KRX 현물·선물 시세 수집기 구현 후, `2021-12 ~ 2026-11` 데이터 수집 및 품질 점검 완료(FOMC는 첫 변화량 계산용 2021년 마지막 성명서 1건 포함).
- **체결·손익 규칙 확정 및 백테스트**: 계약 수 정수화·리밸런싱 밴드·롤오버·거래비용·갭 손익 귀속 규칙을 확정해 백테스트와 대조군 비교 실행.
- **NH선물 REST API 연동 및 최종 산출물**: 모의계좌 조회·주문 연동, 실행 기록(`results/`) 및 화면 캡처(`screenshots/`) 확보, 최종 보고서와 발표자료 제작.

---

## 5. 다음 주 계획 (8주차: 12/05 ~ 12/10)

| 일정 | 주요 작업 및 산출물 |
| --- | --- |
| `12/05(토) ~ 12/06(일)` | GDELT `2022·2024·2026` 샘플 점검 후 5년 역순 백필, FOMC·LM·KRX 시세 수집 완료. 체결·롤오버·비용·대조군 규칙 최종 확정 |
| `12/07(월) ~ 12/08(화)` | 백테스트 및 대조군 검증 실행, 지연 민감도 점검(마지막 시간봉 제외·1거래일 지연) |
| `12/09(수)` | NH선물 국내 REST API 연동 및 실행 캡처 정리, `week08/README.md` 최종 보고서 작성 |
| `12/10(목)` | `week08/` 최종 제출 및 발표자료(`pptx`/`pdf`) 마감 |
| `12/11(금)` | 최종 발표 및 시연 |

### 8주차 검증의 핵심 질문

8주차 백테스트가 답하려는 핵심 질문은 하나다.

> “대체지표(`h_alt`)가 **실제로 위험한 날을 구별해 방어했는가**, 아니면 **단순히 평소에도 선물을 더 많이 매도해서 손실이 줄어든 것인가**?”

이를 공정하게 가리기 위해 무헤지·`h_mkt` 단독 전략에 더해 두 가지 대조군을 함께 비교할 예정이다.
1. **낮춘 목표변동성 대조군**: 학습기간에서 개선 전략과 평균 헤지비율이 같아지도록 목표변동성만 낮춘 순수 가격 기반 전략과 비교해, 단순 헤지 확대 효과를 분리한다.
2. **순환 이동**(Placebo) 대조군: 개선 전략이 실제로 추가 매도한 헤지 경로의 날짜만 어긋나게 이동시켜, 경보 시점 자체가 하방 방어에 기여했는지 확인한다.

아울러 `09:05` 체결 전후의 갭 손익을 엄격히 분리하는 손익 귀속 규칙을 8주차 초에 확정한다. 새벽 악재로 이미 발생한 시가 갭 하락을 당일 추가 매도가 막은 것처럼 부풀리지 않도록, 전일 종가부터 체결 전까지의 손익은 기존 포지션에, 체결 이후 손익부터 새 포지션에 귀속해 평가할 계획이다.

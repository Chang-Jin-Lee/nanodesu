<div align="center">
  <img src="assets/alice_face.png" width="120" alt="Alice" />

  # nanodesu 🐰📖

  <sub>서브컬쳐(애니메이션·게임) 최신 동향을 Global / Japan 두 축으로 자동 정리하는 트렌드 리포트</sub>

  <!--START_SECTION:last-updated-->
Last updated: 2026-07-18 15:01 UTC
<!--END_SECTION:last-updated-->
</div>

---

## 📖 이 레포는 무엇인가요?

`nanodesu`는 GitHub Actions가 월/수/금마다 애니메이션·게임 뉴스, AniList 트렌딩 데이터, 일본 잡지·콜라보카페 정보를 수집해서 **언급량 기반 트렌딩 랭킹(최근 7일 / 30일)** 과 **일본 콜라보 이벤트 캘린더**를 자동으로 갱신하는 저장소입니다.

- 🌐 [Global 리포트 전체 보기](reports/global.md)
- 🎌 [Japan 리포트 전체 보기](reports/japan.md)

## 🌐 Global — Anime Buzz Top 5 (최근 7일)

<!--START_SECTION:global-anime-top5-->
| # | Title | Mentions | Δ | Sources |
|---|---|---|---|---|
| 1 | ONE PIECE | 4 | NEW | animecorner, ann |
| 2 | Bleach | 3 | NEW | animecorner, reddit_gachagaming |
| 3 | The Frontier Lord Begins with Zero Subjects | 3 | NEW | animecorner, ann, reddit_anime |
| 4 | Chainsaw Man | 2 | NEW | ann, reddit_anime |
| 5 | Jujutsu Kaisen | 2 | NEW | ann, reddit_anime |

<!--END_SECTION:global-anime-top5-->

## 🌐 Global — Game Buzz Top 5 (최근 7일)

<!--START_SECTION:global-game-top5-->
| # | Title | Mentions | Δ | Sources |
|---|---|---|---|---|
| 1 | Zenless Zone Zero | 5 | NEW | gematsu, reddit_gachagaming, rpgsite, steam-4162040 |
| 2 | Honkai: Star Rail | 1 | NEW | reddit_gachagaming |
| 3 | Umamusume: Pretty Derby | 1 | NEW | animecorner |

<!--END_SECTION:global-game-top5-->

## 🎌 Japan — Anime Buzz Top 5 (최근 7일)

<!--START_SECTION:japan-anime-top5-->
| # | Title | Mentions | Δ | Sources |
|---|---|---|---|---|
| 1 | ONE PIECE | 2 | NEW | shonenjump |
| 2 | Demon Slayer: Kimetsu no Yaiba | 1 | NEW | animeanime |
| 3 | GTO | 1 | NEW | shonenmagazine |
| 4 | Jujutsu Kaisen | 1 | NEW | animeanime |

<!--END_SECTION:japan-anime-top5-->

## 🎌 Japan — Game Buzz Top 5 (최근 7일)

<!--START_SECTION:japan-game-top5-->
| # | Title | Mentions | Δ | Sources |
|---|---|---|---|---|
| 1 | Zenless Zone Zero | 2 | NEW | fourgamer |
| 2 | Honkai: Star Rail | 1 | NEW | fourgamer |

<!--END_SECTION:japan-game-top5-->

전체 이벤트 캘린더(콜라보 카페·팝업·컨벤션 일정)는 [reports/japan.md](reports/japan.md)에서 확인할 수 있습니다.

## 🛠️ 어떻게 동작하나요?

```
fetch_all.py → extract_mentions.py → rank_trends.py → build_events.py → render_reports.py
     │                │                    │                │                  │
  RSS/API/         watchlist.yaml       7d/30d 윈도우      이벤트 병합       README/reports
  스크레이핑         매칭                집계               ·중복제거·정렬     자동 갱신
```

원자료는 `data/raw/`, 집계 결과는 `data/trends/`·`data/events/`에 날짜별로 버전 관리됩니다. 자세한 아키텍처는 [설계 문서](docs/superpowers/specs/2026-07-18-subculture-trend-tracker-design.md)를 참고하세요.

## 🐰 About Alice

<img src="assets/alice_upper.png" width="200" align="right" alt="Alice upper body" />

이 저장소의 마스코트, **앨리스**입니다. 매번 리포트가 갱신될 때마다 가장 먼저 소식을 확인하는 담당이에요.

<br clear="right"/>

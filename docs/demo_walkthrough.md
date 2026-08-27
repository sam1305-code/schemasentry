# Three-minute demo: customer identifier migration

1. **Original contract:** customer-profile-service returns `customerId: string`.
2. **Modified contract:** v2 returns required `customer_id: integer`.
3. **Detection:** deterministic OpenAPI comparison emits removal/addition facts; the database parser
   independently observes `VARCHAR → BIGINT`.
4. **Dependency inference:** recommendation has explicit config and generated-client access to
   `customerId` (strong). Analytics consumes recommendation events containing the old field (transitive).
   Notification only mentions CustomerProfile and its actual order payload has no identifier. Campaign
   has a stale README claim but a current payload with no profile field. Order has code supporting both.
5. **Retrieval:** the hybrid query returns the profile migration note, recommendation client evidence,
   payloads, and compatibility adapter, deduplicated by file.
6. **Hypotheses:** candidate impacts are generated only for graph/evidence candidates.
7. **Validation:** recommendation is `SUPPORTED`; analytics is a transitive possible impact;
   notification and campaign expose conflicts/insufficient evidence; order is `REJECTED` as a break
   hypothesis because its adapter supports both names.
8. **Blast radius:** confidence-weighted direct/transitive exposure feeds the transparent 0–100 score.
9. **Migration:** update recommendation DTO/client first, preserve an alias window, then update the
   analytics event consumer. Verify campaign ownership instead of trusting its stale README.
10. **Tests:** generated candidates cover provider response shape, recommendation integration, and
    consumer/provider contract compatibility. They are proposals and never modify source code.

## Example execution trace

| Node | Input/tool result summary | Tool | Next |
|---|---|---|---|
| `detect_changes` | 20 normalized changes | version comparators | `classify_change` |
| `resolve_dependencies` | 27 confidence-weighted edges | multi-source inference | `retrieve_context` |
| `retrieve_context` | 36 chunks searched | metadata hybrid retrieval | `generate_hypotheses` |
| `generate_hypotheses` | 75 candidates | bounded hypothesis template | `validate_hypotheses` |
| `validate_hypotheses` | conflicts and adapters applied | field evidence validator | `rank_impacted_services` |
| `rank_impacted_services` | 75 impact assertions | transparent score | `generate_recommendations` |
| `generate_recommendations` | offline fallback used | typed template | `generate_tests` |
| `generate_tests` | 60 candidates | test template | `compose_report` |

Counts are from one local showcase run and may change with the corpus. The API/UI trace contains exact
per-node latency, input summary, result summary, and route for each execution.

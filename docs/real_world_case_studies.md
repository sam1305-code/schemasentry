# Real-World Case Studies

These are exploratory validations, not benchmark scores. There is no claim that SchemaSentry finds
every meaningful change or that the output is complete ground truth.

## Swagger Petstore v3 1.0.7 → 1.0.9

- Source: [swagger-api/swagger-petstore](https://github.com/swagger-api/swagger-petstore)
- License: Apache-2.0
- Compared: tags `swagger-petstore-v3-1.0.7` and `swagger-petstore-v3-1.0.9`,
  `src/main/resources/openapi.yaml`
- Output: 0 supported structural changes.
- Limitation: a zero result means the engine found no changes in its supported taxonomy, not that the
  repository tags are behaviorally identical.

## Petstore OAS 3.0 example → OAS 3.1 code-first example

- Source and license: same repository, Apache-2.0.
- Compared: tag `swagger-petstore-v3-1.0.9` resource spec with
  `swagger-petstore-v31-1.0.10` code-first spec.
- Output: 28 changes: 11 endpoint removals, 2 method removals, 6 request-property additions, and
  9 response-property additions.
- Limitation: these are maintained example variants, not a guaranteed chronological migration. The
  output demonstrates third-party parsing but must not be interpreted as independently verified breaks.

## Petstore v3 1.0.7 → OAS 3.1 code-first example

- Output: 28 changes with the same broad surface gap.
- Usefulness: confirms repeatability across a second tagged baseline.
- Limitation: no consumer repositories or independently curated labels are available, so dependency
  impact and recall are not scored.

Machine-readable observations are in `evaluation/real_world_case_studies.json`.


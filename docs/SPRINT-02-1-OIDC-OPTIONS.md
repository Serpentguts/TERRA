# Sprint 02.1 | Identity integration options

Research only, 2026-12-25. No tenant, library install, billing action, provider call with credentials or dependency selection. Recheck versions, regional prices and features before procurement. None of these options supplies TERRA object authorization.

## Recommendation

Evaluate Authlib with a managed OIDC tenant first, then repeat the same conformance suite against Keycloak before committing to a provider. Prefer Auth0 for a small hosted comparison if procurement allows its data handling and the required MFA tier. Consider Cognito for an AWS-operated environment. Prefer a self-managed Keycloak deployment only if the team can own patching, uptime and recovery. No account pilot until these choices pass independent review.

| Python client | Fit and maintenance evidence | Tradeoffs |
|---|---|---|
| [Authlib](https://pypi.org/project/Authlib/) | Active release history and a Flask client. First choice for a standards-based relying party. | More explicit decisions on discovery, claim validation, provider registration, session binding, key rollover and failure handling. Review supported JOSE path and transitive dependencies at selection. |
| [Flask-OIDC](https://pypi.org/project/flask-oidc/) | Flask extension with higher-level conventions. Compare integration effort and its release cadence against direct Authlib. | Audit every automatically registered route, cookie, redirect and token cache. Reject defaults that bypass the service guard. It is an integration alternative, not independent validation of its underlying stack. |
| [MSAL Python](https://pypi.org/project/msal/) | Maintained [Microsoft identity integration](https://learn.microsoft.com/en-us/entra/msal/python/getting-started/acquiring-tokens). Consider for a future professional Entra federation requirement. | Stronger coupling to Microsoft's authority model, account selection and token cache. Keep behind an adapter. Not the general multi-provider default. |

No per-user SDK fee assumed for open-source use. Budget library maintenance, security response, testing and possible enterprise support separately. Verify licenses and support lifetimes on the exact versions. Do not implement a token parser, signing scheme or provider protocol locally.

## Operating-cost examples

USD monthly illustrations using published examples, not quotes. MAU means monthly active users. Excludes engineering time, tax, outbound communications, incident response and data transfer.

- [Auth0 pricing](https://auth0.com/pricing) lists a free tier up to 25,000 MAUs and a starting paid price of $35/month. A free user allowance does not guarantee the required MFA, organization isolation, log retention, residency or enterprise federation. Obtain a price for those specific features and user mix.
- [Amazon Cognito pricing](https://aws.amazon.com/cognito/pricing/) illustrates Essentials at $0.015 per eligible direct MAU above 10,000. At 20,000 direct users under those assumptions, 10,000 billable users cost $150/month. SAML/OIDC federation has a separate allowance. Model SMS, email, machine tokens, threat protection and regional eligibility separately. Avoid using pool IDs or groups as domain ownership.
- [Keycloak](https://www.keycloak.org/) self-hosting avoids a managed MAU tariff. Cost monthly compute replicas, database capacity and failover, backups, monitoring, email, upgrade rehearsals and on-call labor. For example, four operations hours at an assumed $75/hour add $300 before infrastructure. This is an illustrative labor assumption. See the [production guide](https://www.keycloak.org/server/configuration-production).

## Required comparison before any real login

Use [OAuth security BCP](https://www.rfc-editor.org/rfc/rfc9700.html) and the [OIDC Core validation rules](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation). Require an allowlisted issuer, exact callback, code flow with PKCE, single-use state and nonce, validated issuer, subject, audience, authorized party where required, signature, time windows and provider key rotation. Never use a browser-supplied profile as proof. No identity linking by email. Require explicit account linking and continuity checks for provider migration. Rehearse recovery and disablement propagation, including failure of logout callbacks and directory outages.

Run the same fake-clock, invalid-claim, replay, key rotation, CSRF, provider outage, expiry and switch scenarios for each candidate. Test redirects and origin separation, callback logs, browser history, error redaction, session revocation and provider deprovisioning. No provider token in the browser journal. Require a dependency inventory, pinned versions, advisories, rollback and an operator before adoption.

Identity yields only the verified issuer/subject pair. Roles, workspace authority, evidence references, inference outputs, notification routing and any future settlement decisions stay in distinct domain boundaries. No provider SDK in those services, no wallet, no blockchain or payment dependency. No settlement integration is implemented.

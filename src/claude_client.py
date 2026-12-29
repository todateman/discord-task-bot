"""Claude API クライアントの生成。

Fly.io 上で ANTHROPIC_FEDERATION_RULE_ID が設定されていれば
ワークロード ID フェデレーション（API キー不要）を使う。
それ以外は SDK の既定（ANTHROPIC_API_KEY など）を使う。

`python -m src.claude_client` を Fly のマシン上で実行すると、
フェデレーション規則の設定に使う ID トークンのクレームを表示する。
"""
import base64
import json
import os

import anthropic
import httpx2
from anthropic import WorkloadIdentityCredentials

import src.config  # noqa: F401  （.env の読み込み）

FLY_API_SOCKET = "/.fly/api"
AUDIENCE = "https://api.anthropic.com"


def fetch_fly_identity_token() -> str:
    """Fly.io が発行する OIDC トークンを取得する（交換のたびに新しく発行）"""
    with httpx2.Client(transport=httpx2.HTTPTransport(uds=FLY_API_SOCKET), timeout=10) as http:
        resp = http.post("http://localhost/v1/tokens/oidc", json={"aud": AUDIENCE})
        resp.raise_for_status()
        return resp.text.strip()


def create_client() -> anthropic.Anthropic:
    rule_id = os.getenv("ANTHROPIC_FEDERATION_RULE_ID")
    if not (rule_id and os.path.exists(FLY_API_SOCKET)):
        return anthropic.Anthropic()

    # credentials を明示すると、ANTHROPIC_API_KEY が残っていても使われない
    return anthropic.Anthropic(
        credentials=WorkloadIdentityCredentials(
            identity_token_provider=fetch_fly_identity_token,
            federation_rule_id=rule_id,
            organization_id=os.environ["ANTHROPIC_ORGANIZATION_ID"],
            service_account_id=os.getenv("ANTHROPIC_SERVICE_ACCOUNT_ID") or None,
            workspace_id=os.getenv("ANTHROPIC_WORKSPACE_ID") or None,
        )
    )


if __name__ == "__main__":
    # トークン本体は表示しない（クレームのみ）
    payload = fetch_fly_identity_token().split(".")[1]
    claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    for key in ("iss", "sub", "aud"):
        print(f"{key}: {claims.get(key)}")

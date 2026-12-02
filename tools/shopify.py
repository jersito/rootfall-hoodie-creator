"""Shopify Admin API for store rkht61-aa through the Dev Dashboard app (client credentials from ../.env).

python3 shopify.py check        token works, shows granted scopes
python3 shopify.py draft        creates the custom hoodie product as a DRAFT (never published)
"""
import json
import os
import sys
import urllib.parse
import urllib.request

API = "2025-10"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def env():
    with open(os.path.join(ROOT, ".env")) as f:
        return dict(l.strip().split("=", 1) for l in f if "=" in l and not l.startswith("#"))


def token():
    e = env()
    body = urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": e["SHOPIFY_CLIENT_ID"], "client_secret": e["SHOPIFY_CLIENT_SECRET"]}).encode()
    with urllib.request.urlopen(f"https://{e['SHOPIFY_SHOP']}.myshopify.com/admin/oauth/access_token", data=body, timeout=30) as r:
        j = json.load(r)
    return e["SHOPIFY_SHOP"], j["access_token"], j.get("scope", "")


def gql(query, variables=None):
    shop, tok, _ = token()
    req = urllib.request.Request(f"https://{shop}.myshopify.com/admin/api/{API}/graphql.json", data=json.dumps({"query": query, "variables": variables or {}}).encode(),
                                 headers={"X-Shopify-Access-Token": tok, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def draft():
    q = """mutation($p: ProductCreateInput!) { productCreate(product: $p) { product { id handle status } userErrors { field message } } }"""
    p = {"title": "Rootfall Custom Hoodie", "status": "DRAFT", "productType": "Hoodie", "vendor": "Rootfall", "tags": ["hoodie-creator"],
         "descriptionHtml": "<p>Design your own Rootfall banner hoodie: icon, colours, back icon and sleeves.</p>"}
    return gql(q, {"p": p})


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "check":
        print("token ok, scopes:", token()[2])
    elif cmd == "draft":
        print(json.dumps(draft()["data"]["productCreate"], indent=1))

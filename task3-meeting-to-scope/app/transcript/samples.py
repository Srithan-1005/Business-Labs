SYNTHETIC_TRANSCRIPTS = [
    {
        "key": "initial_discovery",
        "title": "[SYNTHETIC] Acme Legal Directory — Initial Discovery Call",
        "client_name": "Acme Legal Network",
        "meeting_type": "initial",
        "is_synthetic": True,
        "transcript_text": (
            "[SYNTHETIC DEVELOPMENT FIXTURE — NOT A REAL RECORDED SESSION]\n"
            "Consultant (Sarah): Welcome to the discovery call! What are your main goals for launching on Brilliant Directories?\n"
            "Client (David): Our main goal is to launch a national legal directory with 3 paid membership tiers by Q2.\n"
            "Client (David): Right now our biggest pain point is manually tracking member renewals in spreadsheets.\n"
            "Client (David): We need Stripe payment gateway connected for recurring monthly and annual subscriptions.\n"
            "Client (David): We also require configuring membership plans and pricing for Free, Silver, and Gold tiers.\n"
            "Client (David): We must import 2,500 existing attorney listings via CSV before launch.\n"
            "Client (David): We need custom domain and SSL setup on directory.acmelegal-demo.org.\n"
            "Consultant (Sarah): Agreed, we will configure Stripe, membership tiers, CSV import, and SSL natively.\n"
            "Client (David): Also, can you confirm whether we need Zapier webhooks for new lead notifications? Let's keep that as an open question for our ops team.\n"
        ),
    },
    {
        "key": "followup_scope_change",
        "title": "[SYNTHETIC] Acme Legal Directory — Follow-Up Scope Review",
        "client_name": "Acme Legal Network",
        "meeting_type": "follow_up",
        "is_synthetic": True,
        "transcript_text": (
            "[SYNTHETIC DEVELOPMENT FIXTURE — NOT A REAL RECORDED SESSION]\n"
            "Consultant (Sarah): Thanks for joining the follow-up review after reviewing v1 of the Scope of Work.\n"
            "Client (David): We still need Stripe payment gateway connected for recurring monthly and annual subscriptions.\n"
            "Client (David): We also still require configuring membership plans and pricing for Free, Silver, and Gold tiers.\n"
            "Client (David): However, we changed our mind on the CSV import: instead of a one-time CSV import, we require an automated bidirectional NetSuite ERP API sync for member profiles.\n"
            "Client (David): Also, we want to add an advanced reporting dashboard with cohort retention charts for our executives.\n"
            "Client (David): We no longer need custom domain and SSL setup because our IT team already configured it.\n"
        ),
    },
    {
        "key": "enterprise_sso_discovery",
        "title": "[SYNTHETIC] MedAssoc Enterprise — SSO & Webhook Discovery",
        "client_name": "MedAssoc Global",
        "meeting_type": "initial",
        "is_synthetic": True,
        "transcript_text": (
            "[SYNTHETIC DEVELOPMENT FIXTURE — NOT A REAL RECORDED SESSION]\n"
            "Consultant (Maya): Let's review your technical requirements for MedAssoc Global.\n"
            "Client (Elena): Our target launch deadline is March 30, and our approved budget is $15,000.\n"
            "Client (Elena): We require Okta SAML SSO integration so 4,000 physicians can log in with hospital credentials.\n"
            "Client (Elena): We need webhooks and Zapier integration to push new member signups into HubSpot.\n"
            "Client (Elena): Must comply with strict HIPAA data handling constraints—no patient PHI may be stored.\n"
            "Client (Elena): Maybe we also want a mobile app wrapper? We are not sure yet if that is Phase 1 or Phase 2.\n"
        ),
    },
]

TRANSCRIPT_TEMPLATE = """# Role-Play Meeting Transcript Template
Meeting Title:
Client Name:
Date:
Participants:

[00:00] Consultant:
[00:30] Client:
"""

from app.store import KnowledgeStore


SEED_ARTICLES = [
    {
        "source_url": (
            "https://support.brilliantdirectories.com/support/solutions/articles/"
            "5000558357-can-i-send-a-mass-email-campaign-using-brilliant-directories-"
        ),
        "title": "Can I send a mass email campaign using Brilliant Directories?",
        "content": (
            "The built-in email system is intended for active members who opted in "
            "to receive messages, such as a monthly newsletter. It also sends "
            "transactional messages related to member activity. Sending unsolicited "
            "bulk email to claim listings or imported contacts can be treated as "
            "spam, violate email rules, harm domain reputation, and risk account "
            "restrictions. For help, contact support@brilliantdirectories.com or "
            "create a ticket in the account dashboard."
        ),
    },
    {
        "source_url": (
            "https://support.brilliantdirectories.com/support/solutions/articles/"
            "5000558363-emails-email-accounts"
        ),
        "title": "Emails: Email Accounts",
        "content": (
            "Domain mailboxes are managed in Settings > Domain Manager > Mailboxes. "
            "Connect a custom domain first; a free directoryup.com address does not "
            "have its own mailboxes. Mailboxes on the site's hosting receive mail "
            "only when the domain's MX records point to that hosting. In the admin, "
            "open Emails > Email Accounts to reach the Mailboxes tab. Add a mailbox "
            "to create one; mailbox actions include webmail, setup instructions, "
            "password or storage changes, and deletion. Email replies go to the "
            "address that sent the original message."
        ),
    },
]


def load_seed_articles(store: KnowledgeStore) -> None:
    for article in SEED_ARTICLES:
        store.upsert_document(**article, source_type="web")

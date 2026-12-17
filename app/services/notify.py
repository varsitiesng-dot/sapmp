from app.models import db, Notification


def notify(user_id: int, message: str, link: str = None):
    n = Notification(user_id=user_id, message=message, link=link)
    db.session.add(n)
    db.session.commit()
    return n

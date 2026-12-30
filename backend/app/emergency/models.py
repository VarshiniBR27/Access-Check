from ..extensions import db
from ..models import iso, utcnow

EMERGENCY_ACTIONS = {"created", "accepted", "assistance_provided", "resolved", "cancelled"}


class EmergencyResponseLog(db.Model):
    __tablename__ = "emergency_response_logs"

    id = db.Column(db.Integer, primary_key=True)
    sos_request_id = db.Column(
        db.Integer, db.ForeignKey("sos_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    responder_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"))
    action = db.Column(db.String(30), nullable=False, index=True)
    previous_status = db.Column(db.String(20))
    new_status = db.Column(db.String(20))
    note = db.Column(db.Text)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utcnow)

    sos_request = db.relationship("SosRequest", backref="response_logs")
    responder = db.relationship("User")

    def to_dict(self):
        return {
            "id": self.id,
            "action": self.action,
            "previous_status": self.previous_status,
            "new_status": self.new_status,
            "note": self.note,
            "responder": self.responder.name if self.responder else None,
            "created_at": iso(self.created_at),
        }

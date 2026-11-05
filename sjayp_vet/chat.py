"""Owner-vet messaging for a consultation: open from confirmation until the follow-up window ends."""

import frappe
from frappe import _
from frappe.query_builder.functions import Count
from frappe.utils import get_datetime, now_datetime

from sjayp_vet.permissions import is_staff

OPEN_STATUSES = ("Confirmed", "In Progress", "Awaiting Notes")
MAX_BODY = 2000
FIELDS = ("name", "consult", "sender_role", "body", "attachment", "read_at", "creation")
EVENT = "sjayp_vet_message"


def participants(consult):
	return (
		frappe.db.get_value("Pet Owner", consult.pet_owner, "user"),
		frappe.db.get_value("Veterinarian", consult.vet, "user"),
	)


def role_of(consult, user=None):
	user = user or frappe.session.user
	owner_user, vet_user = participants(consult)
	if user == owner_user:
		return "Owner"
	if user == vet_user:
		return "Vet"
	if is_staff(user):
		return "Support"
	return None


def is_open(consult):
	if consult.status in OPEN_STATUSES:
		return True
	return (
		consult.status == "Completed"
		and bool(consult.follow_up_until)
		and now_datetime() <= get_datetime(consult.follow_up_until)
	)


def _consult_for(consult_name):
	consult = frappe.get_doc("Teleconsultation", consult_name)
	role = role_of(consult)
	if not role:
		frappe.throw(_("Not permitted."), frappe.PermissionError)
	return consult, role


def _own_private_file(file_url):
	name = frappe.db.get_value("File", {"file_url": file_url, "is_private": 1, "owner": frappe.session.user})
	if not name:
		frappe.throw(_("Attach a file you uploaded from this account."))
	return name


def send(consult_name, body=None, attachment=None):
	consult, role = _consult_for(consult_name)
	if role != "Support" and not is_open(consult):
		frappe.throw(
			_("Messaging for this consultation has closed. Book a follow-up to talk to the vet again.")
		)
	body = (body or "").strip()
	if not body and not attachment:
		frappe.throw(_("Write a message or attach a file."))
	if len(body) > MAX_BODY:
		frappe.throw(_("Messages can be up to {0} characters.").format(MAX_BODY))
	file_name = _own_private_file(attachment) if attachment else None

	message = frappe.get_doc(
		{
			"doctype": "Consultation Message",
			"consult": consult.name,
			"sender": frappe.session.user,
			"sender_role": role,
			"body": body,
			"attachment": attachment,
		}
	).insert(ignore_permissions=True)

	if file_name:
		# Linking the file to the message lets the other participant read it through the message's permissions.
		frappe.db.set_value(
			"File",
			file_name,
			{
				"attached_to_doctype": "Consultation Message",
				"attached_to_name": message.name,
				"attached_to_field": "attachment",
			},
		)

	payload = {f: message.get(f) for f in FIELDS}
	for user in participants(consult):
		frappe.publish_realtime(EVENT, payload, user=user, after_commit=True)
	return payload


def list_messages(consult_name, since=None):
	consult, role = _consult_for(consult_name)
	filters = {"consult": consult.name}
	if since:
		filters["creation"] = [">", get_datetime(since)]
	messages = frappe.get_all(
		"Consultation Message", filters=filters, fields=list(FIELDS), order_by="creation asc", limit=500
	)
	_mark_read(consult.name, role)
	return {
		"messages": messages,
		"role": role,
		"open": is_open(consult),
		"closes_at": consult.follow_up_until,
	}


def _mark_read(consult_name, reader_role):
	if reader_role == "Support":
		return
	msg = frappe.qb.DocType("Consultation Message")
	(
		frappe.qb.update(msg)
		.set(msg.read_at, now_datetime())
		.where(msg.consult == consult_name)
		.where(msg.sender_role != reader_role)
		.where(msg.read_at.isnull())
	).run()


def unread_counts(consult_names, reader_role):
	if not consult_names:
		return {}
	msg = frappe.qb.DocType("Consultation Message")
	rows = (
		frappe.qb.from_(msg)
		.select(msg.consult, Count("*"))
		.where(msg.consult.isin(consult_names))
		.where(msg.sender_role != reader_role)
		.where(msg.read_at.isnull())
		.groupby(msg.consult)
	).run()
	return dict(rows)

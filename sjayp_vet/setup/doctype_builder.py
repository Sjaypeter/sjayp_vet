"""Helpers for creating DocTypes from code in developer mode (used by phase bootstrap scripts)."""

import frappe
from frappe import _


def field(fieldname, fieldtype="Data", label=None, **props):
	return {
		"fieldname": fieldname,
		"fieldtype": fieldtype,
		"label": label or fieldname.replace("_", " ").title(),
		**props,
	}


def section(fieldname, label=""):
	return {"fieldname": fieldname, "fieldtype": "Section Break", "label": label}


def column(fieldname):
	return {"fieldname": fieldname, "fieldtype": "Column Break"}


def perm(role, write=0, create=0, delete=0, permlevel=0):
	return {
		"role": role,
		"read": 1,
		"write": write,
		"create": create if permlevel == 0 else 0,
		"delete": delete if permlevel == 0 else 0,
		"permlevel": permlevel,
	}


FULL = [perm("System Manager", 1, 1, 1), perm("Platform Admin", 1, 1, 1)]


def create_doctypes(specs):
	if not frappe.conf.developer_mode:
		frappe.throw(_("Turn on developer_mode for this site first."))
	for spec in specs:
		if frappe.db.exists("DocType", spec["name"]):
			print(f"skip {spec['name']} (exists)")
			continue
		frappe.get_doc({"doctype": "DocType", "custom": 0, **spec}).insert()
		print(f"created doctype {spec['name']}")


def add_fields(doctype, fields, insert_after):
	"""Insert fields into an existing app DocType after `insert_after` (skips ones that exist)."""
	if not frappe.conf.developer_mode:
		frappe.throw(_("Turn on developer_mode for this site first."))
	doc = frappe.get_doc("DocType", doctype)
	existing = {f.fieldname for f in doc.fields}
	new = [f for f in fields if f["fieldname"] not in existing]
	if not new:
		print(f"skip fields on {doctype} (exist)")
		return
	position = next(i for i, f in enumerate(doc.fields) if f.fieldname == insert_after) + 1
	rows = [doc.append("fields", f) for f in new]
	for row in rows:
		doc.fields.remove(row)
	doc.fields[position:position] = rows
	for idx, row in enumerate(doc.fields, start=1):
		row.idx = idx
	doc.save()
	print(f"added {[f['fieldname'] for f in new]} to {doctype}")

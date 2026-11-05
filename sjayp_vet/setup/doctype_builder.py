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

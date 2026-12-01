# CDIF SHACL shapes (vendored)

`CDIF-Complete-Shapes.ttl` and `CDIF-Discovery-Shapes.ttl` are copied unchanged from the CDIF validation repository
(Apache-2.0), https://github.com/Cross-Domain-Interoperability-Framework/validation,
`ShaclValidation/` at commit ee4edc8901f671fdaaf3d26bd65f96a234a7fa1d.

The Complete profile covers Discovery, DataDescription and DataStructure. A save to
QLever and `POST /api/files/{id}/cdif/check` validate against it; problems are
reported, not enforced. `DDI_CDIF_SHACL_SHAPES` points at another shapes file.

Image records declare only the core and discovery profiles, so the image Check
(`POST /api/images/{id}/check`) validates against `CDIF-Discovery-Shapes.ttl`; the
override above does not apply to it.

To update: copy the files again from the new commit and change the commit above.

## Manifest rules (patched)

`CDIF-Manifest-Rules.shacl` is `manifestRules.shacl` from the CDIF Manifest profile
repository (CC-BY-4.0), https://github.com/Cross-Domain-Interoperability-Framework/profile-manifest,
tag `v1.1.1` (commit 5d77fab058f0d62007291baeb3799147900b76db). It checks the
collection record (`cdifmetadata.json`) of an image collection's RO-Crate download
(`POST /api/images/{id}/package/check`).

One patch: upstream finds the catalog record by `schema:additionalType "dcat:CatalogRecord"`
as a string. Our records, the CDIF examples and the Discovery shapes give it as the
IRI `dcat:CatalogRecord`, so the two SPARQL targets (`CDIFManifestConformsToShape`,
`CDIFManifestShape`) accept either form, as the Discovery shapes already do. Without the
patch the conformance rule matches no node and passes without checking anything.

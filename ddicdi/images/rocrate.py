"""An image collection as an RO-Crate: the CDIF Manifest profile's package.

The zip holds, beside the images when they are included::

    ro-crate-metadata.json   RO-Crate 1.2: what is in the package
    cdifmetadata.json        CDIF record of the collection (core, discovery, manifest)
    metadata/<image>.cdif.jsonld   each image's own CDIF record, unchanged
    images/<image>           the uploaded files (the crate "with images" only)

``cdifmetadata.json`` describes the collection as a schema:Dataset whose distribution
is the zip, a schema:DataDownload (application/zip) listing every part as a
schema:MediaObject: the images, and each image's record with schema:about pointing at
its image. Its catalog record declares conformance to the manifest profile, and it is
the File in ro-crate-metadata.json that carries ``conformsTo`` the manifest URI, as the
CDIF book's RO-Crate section asks. manifestRules.shacl checks this record; it does not
read ro-crate-metadata.json.

Without the images (the metadata crate), an image is named by its download URL where
the user gave one, otherwise by the path it would have in the crate.

Sizes and checksums follow each specification: the RO-Crate gives ``contentSize`` as a
string of bytes and ``sha256``; the CDIF record gives schema:size as a
schema:QuantitativeValue in bytes and an spdx:checksum (MD5, as each image's record).
"""

from __future__ import annotations

import hashlib
import re
import zipfile
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from ..cdif import convert_document, info_header
from ..cdif.ddicdi_jsonld_to_cdif import NIL_MISSING
from ..cdif.header import _iri
from ..models import Agent
from .cdif import CONFORMS_TO, dumps, image_cdif
from .collection import ORIGINAL_EXT, ImageCollection, ImageItem, ImageStore, collection_title, effective_info

ROCRATE_CONTEXT = "https://w3id.org/ro/crate/1.2/context"
ROCRATE_SPEC = "https://w3id.org/ro/crate/1.2"
MANIFEST = "https://w3id.org/cdif/manifest/1.1"
METADATA_FILE = "ro-crate-metadata.json"
CDIF_FILE = "cdifmetadata.json"
JSONLD = "application/ld+json"

RECORD_NOTE = (
    "Metadata record for a collection of images packaged as an RO-Crate, written by "
    "DDI-CDI Studio in the CDIF discovery and manifest profiles. Each image has its own "
    "CDIF record in the package."
)

_URL = re.compile(r"^https?://\S+$")


def _safe_stem(name: str) -> str:
    stem = "".join(c if (c.isascii() and c.isalnum()) or c in "-_." else "_" for c in Path(name).stem)
    return stem.strip(".") or "image"


def _unique(stem: str, ext: str, taken: set[str]) -> str:
    name, n = f"{stem}{ext}", 2
    while name.lower() in taken:
        name, n = f"{stem}-{n}{ext}", n + 1
    taken.add(name.lower())
    return name


@dataclass
class Part:
    """One image of the crate: where it and its record go, and what is known of it."""

    item: ImageItem
    title: str
    description: str
    license: str
    path: str  # images/<name>: in the crate, or where it would be
    record_path: str  # metadata/<name>.cdif.jsonld
    record: bytes  # the image's CDIF record as written
    original: Path | None  # the file put in the crate; None in a metadata crate
    content_url: str  # the user's download URL when it is an http(s) URL, else ""

    @property
    def included(self) -> bool:
        return self.original is not None

    @property
    def locator(self) -> str:
        """Where the image is: its path in the crate, or its download URL when the crate
        does not hold it (its would-be path when there is no URL either)."""
        if not self.included and self.content_url:
            return self.content_url
        return self.path


@dataclass
class Crate:
    with_images: bool
    zip_name: str
    parts: list[Part]
    record: dict  # cdifmetadata.json
    record_bytes: bytes
    metadata: dict  # ro-crate-metadata.json
    metadata_bytes: bytes

    @property
    def size_estimate(self) -> int:
        """Bytes the zip will take, about (the images are stored, not compressed)."""
        files = sum(p.item.size for p in self.parts if p.included)
        return files + len(self.record_bytes) + len(self.metadata_bytes) + sum(len(p.record) for p in self.parts)


def package_iri(coll: ImageCollection) -> str:
    return coll.bundle.record_id.strip() or f"urn:uuid:{coll.doc_uuid}"


def full_crate_available(coll: ImageCollection, store: ImageStore) -> bool:
    """Whether every image's uploaded file is kept (not for images opened from QLever)."""
    return bool(coll.images) and all(store.original(coll.uid, i) is not None for i in coll.images)


def zip_name(coll: ImageCollection, with_images: bool) -> str:
    stem = _safe_stem(collection_title(coll).replace(" ", "_"))[:60].strip("_-.") or "images"
    return f"{stem}_RO-Crate{'' if with_images else '_metadata'}.zip"


def _parts(coll: ImageCollection, store: ImageStore, with_images: bool) -> list[Part]:
    parts, taken_images, taken_records = [], set(), set()
    for item in coll.images:
        info = effective_info(coll.bundle, item)
        stem = _safe_stem(item.filename)
        ext = Path(item.filename).suffix.lower() or ORIGINAL_EXT.get(item.mime, "")
        if not re.fullmatch(r"\.[a-z0-9]{1,5}", ext):
            ext = ORIGINAL_EXT.get(item.mime, "")
        url = info.content_url.strip()
        parts.append(Part(
            item=item,
            title=info.title,
            description=info.description.strip(),
            license=info.license.strip(),
            path="images/" + _unique(stem, ext, taken_images),
            record_path="metadata/" + _unique(stem, ".cdif.jsonld", taken_records),
            record=dumps(image_cdif(coll, item)).encode(),
            original=store.original(coll.uid, item) if with_images else None,
            content_url=url if _URL.match(url) else "",
        ))
    return parts


def _size(n: int) -> dict:
    return {"@type": ["schema:QuantitativeValue"], "schema:value": n, "schema:unitText": "byte"}


def _md5(value: str) -> dict:
    return {"@type": ["spdx:Checksum"], "spdx:algorithm": "md5", "spdx:checksumValue": value}


def collection_record(coll: ImageCollection, parts: list[Part], name: str) -> dict:
    """``cdifmetadata.json``: the collection as a schema:Dataset, the zip as its
    distribution with a schema:MediaObject per file."""
    iri = package_iri(coll)
    info = replace(coll.bundle, title=collection_title(coll), record_id=iri, content_url="")
    doc = convert_document(info_header(info), "image-collection", explicit_id=iri)

    has_part: list[dict] = []
    for p in parts:
        # A file elsewhere is its URL; one in the package, a fragment of the package's IRI.
        image_id = p.content_url if p.locator == p.content_url else f"{iri}#{p.path}"
        image = {
            "@id": image_id,
            "@type": ["schema:MediaObject"],
            "schema:additionalType": [{"@id": "schema:ImageObject"}],
            "schema:name": p.locator,
            "schema:description": p.title,
            "schema:encodingFormat": [p.item.mime],
        }
        if p.item.size:
            image["schema:size"] = _size(p.item.size)
        if p.item.md5:
            image["spdx:checksum"] = _md5(p.item.md5)
        has_part.append(image)
        has_part.append({
            "@id": f"{iri}#{p.record_path}",
            "@type": ["schema:MediaObject"],
            "schema:name": p.record_path,
            "schema:description": f"CDIF metadata record of the image {p.title}",
            "schema:encodingFormat": [JSONLD],
            "schema:size": _size(len(p.record)),
            "spdx:checksum": _md5(hashlib.md5(p.record).hexdigest()),
            "schema:about": {"@id": image_id},
        })
    doc["schema:distribution"] = [{
        "@type": ["schema:DataDownload"],
        "schema:name": name,
        "schema:encodingFormat": ["application/zip"],
        # The zip has no address of its own: the Discovery shapes require one, so the
        # placeholder the converter writes for any unknown download URL.
        "schema:contentUrl": NIL_MISSING,
        "schema:hasPart": has_part,
    }]
    record = doc["schema:subjectOf"]
    record["schema:description"] = RECORD_NOTE
    record["dcterms:conformsTo"] = [dict(c) for c in CONFORMS_TO] + [{"@id": MANIFEST}]
    return doc


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "agent"


class _Agents:
    """Contextual entities for people and organisations, one per @id."""

    def __init__(self) -> None:
        self.nodes: dict[str, dict] = {}

    def _org(self, name: str, identifier: str) -> str:
        oid = _iri(identifier) or f"#org-{_slug(name)}"
        self.nodes.setdefault(oid, {"@id": oid, "@type": "Organization", "name": name})
        return oid

    def ref(self, agent: Agent) -> dict:
        if agent.kind == "organization":
            return {"@id": self._org(agent.name, agent.identifier)}
        pid = _iri(agent.identifier) or f"#person-{_slug(agent.name)}"
        node = self.nodes.setdefault(pid, {"@id": pid, "@type": "Person", "name": agent.name})
        if agent.affiliation:
            node["affiliation"] = {"@id": self._org(agent.affiliation, agent.affiliation_id)}
        if agent.email:
            node["email"] = agent.email
        return {"@id": pid}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def rocrate_metadata(coll: ImageCollection, parts: list[Part], record_bytes: bytes) -> dict:
    """``ro-crate-metadata.json`` (RO-Crate 1.2), its root generated from the same bundle
    as the CDIF record so the two do not drift apart."""
    b = coll.bundle
    licence = b.license.strip()
    agents = _Agents()
    root: dict = {
        "@id": "./",
        "@type": "Dataset",
        "name": collection_title(coll),
        "description": b.description.strip()
        or f"{len(parts)} image{'' if len(parts) == 1 else 's'}, each with its CDIF metadata record.",
        "datePublished": b.date_published or date.today().isoformat(),
        # RO-Crate requires a licence; the CDIF record writes the same placeholder.
        "license": {"@id": licence or NIL_MISSING},
    }
    if b.date_modified:
        root["dateModified"] = b.date_modified
    # The same identifier as the CDIF record's schema:identifier, so the two are seen to
    # describe one dataset: the user's DOI or URL, otherwise the record's own IRI.
    root["identifier"] = (_iri(b.identifier) or b.identifier.strip()) if b.identifier.strip() else package_iri(coll)
    if b.url.strip():
        root["url"] = b.url.strip()
    keywords = [k.strip() for k in b.keywords if k.strip()]
    if keywords:
        root["keywords"] = keywords
    creators = [agents.ref(a) for a in b.creators if a.name.strip()]
    if creators:
        root["creator"] = creators
    if b.publisher and b.publisher.name.strip():
        root["publisher"] = agents.ref(b.publisher)
    contributors = [agents.ref(a) for a in b.contributors if a.name.strip()]
    if contributors:
        root["contributor"] = contributors

    cdif_file = {
        "@id": CDIF_FILE,
        "@type": "File",
        "name": "CDIF metadata",
        "description": "CDIF record of the collection, conforming to the CDIF core, discovery and manifest profiles",
        "encodingFormat": JSONLD,
        "contentSize": str(len(record_bytes)),
        "sha256": _sha256(record_bytes),
        # Every profile its catalog record declares; the manifest one is what makes it the
        # crate's CDIF metadata file.
        "conformsTo": [dict(c) for c in CONFORMS_TO] + [{"@id": MANIFEST}],
        "about": {"@id": "./"},
    }
    files: list[dict] = []
    for p in parts:
        image: dict = {
            "@id": p.locator,
            "@type": ["File", "ImageObject"],
            "name": p.title,
            "encodingFormat": p.item.mime,
        }
        if p.description:
            image["description"] = p.description
        if p.item.size:
            image["contentSize"] = str(p.item.size)
        if p.included and p.item.sha256:
            image["sha256"] = p.item.sha256
        if p.included and p.content_url:
            image["contentUrl"] = p.content_url
        if p.license and p.license != licence:  # a file's own licence overrides the root's
            image["license"] = {"@id": p.license}
        files.append(image)
    for p in parts:
        files.append({
            "@id": p.record_path,
            "@type": "File",
            "name": f"CDIF record: {p.title}",
            "encodingFormat": JSONLD,
            "contentSize": str(len(p.record)),
            "sha256": _sha256(p.record),
            "about": {"@id": p.locator},
            "conformsTo": [dict(c) for c in CONFORMS_TO],
        })
    root["hasPart"] = [{"@id": CDIF_FILE}] + [{"@id": f["@id"]} for f in files]
    descriptor = {
        "@id": METADATA_FILE,
        "@type": "CreativeWork",
        "conformsTo": {"@id": ROCRATE_SPEC},
        "about": {"@id": "./"},
    }
    return {"@context": ROCRATE_CONTEXT, "@graph": [descriptor, root, cdif_file, *files, *agents.nodes.values()]}


def build(coll: ImageCollection, store: ImageStore, with_images: bool) -> Crate:
    """The crate's metadata. ``with_images`` needs every original
    (``full_crate_available``); raises ValueError otherwise."""
    if with_images and not full_crate_available(coll, store):
        raise ValueError("Not every image's file is kept (images opened from QLever have none)")
    name = zip_name(coll, with_images)
    parts = _parts(coll, store, with_images)
    record = collection_record(coll, parts, name)
    record_bytes = dumps(record).encode()
    metadata = rocrate_metadata(coll, parts, record_bytes)
    return Crate(with_images, name, parts, record, record_bytes, metadata, dumps(metadata).encode())


def write_zip(crate: Crate, out: Path) -> None:
    """The crate as a zip at ``out``: metadata deflated, images stored (already compressed)."""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(METADATA_FILE, crate.metadata_bytes)
        zf.writestr(CDIF_FILE, crate.record_bytes)
        for p in crate.parts:
            zf.writestr(p.record_path, p.record)
        for p in crate.parts:
            if p.original is not None:
                zf.write(p.original, p.path, compress_type=zipfile.ZIP_STORED)


def package_notes(coll: ImageCollection, store: ImageStore) -> list[str]:
    """What the package lacks, in words: shown under Package in the Check (SHACL cannot
    see a placeholder or a stand-in)."""
    notes = []
    b = coll.bundle
    if not b.title.strip():
        notes.append(f"Collection name is missing (the crate is named {collection_title(coll)!r})")
    if not b.identifier.strip():
        notes.append(f"Package identifier is missing (the package is identified by {package_iri(coll)}); "
                     "set a DOI or URL on the Bundle tab")
    if not b.license.strip():
        notes.append(f"Licence is missing (written as the placeholder {NIL_MISSING})")
    if not b.description.strip():
        notes.append("Package description is missing (a generated sentence is used)")
    no_url = [i.filename for i in coll.images if not _URL.match(effective_info(b, i).content_url.strip())]
    if no_url:
        head = ", ".join(no_url[:3]) + (", …" if len(no_url) > 3 else "")
        notes.append(f"{len(no_url)} image{'' if len(no_url) == 1 else 's'} without a download URL ({head}): "
                     "the metadata crate names them by file name only")
    missing = [i.filename for i in coll.images if store.original(coll.uid, i) is None]
    if missing:
        notes.append(f"{len(missing)} image{'' if len(missing) == 1 else 's'} opened from QLever without the file: "
                     "only the metadata crate can be downloaded")
    return notes

/**
 * Kantor Virtual Parenting — Drive Bridge
 * Deploy: Execute as ME; access ANYONE. Authentication uses HMAC + timestamp + nonce.
 * Decision-folder moves are exposed only as a signed backend operation; CEO identity is
 * validated by the Vercel endpoint before it calls this bridge.
 */
const API = 'https://www.googleapis.com/drive/v3/files';
const UPLOAD_API = 'https://www.googleapis.com/upload/drive/v3/files';

function doPost(e) {
  let requestedAction = '';
  try {
    const env = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    const payloadText = String(env.payload || '');
    const p = JSON.parse(payloadText);
    if (!p || typeof p !== 'object' || Array.isArray(p) || typeof p.action !== 'string') throw new Error('Payload tidak valid');
    requestedAction = p.action;
    verifyEnvelope_(env, payloadText, p.action);
    let result;
    switch (p.action) {
      case 'health': result = health_(); break;
      case 'folder_info': result = folderInfo_(String(p.folder_id || '')); break;
      case 'list_folder': result = listFolder_(p); break;
      case 'create_upload': result = createUpload_(p); break;
      case 'inspect_upload': result = inspectUpload_(p); break;
      case 'inspect_upload_by_name': result = inspectUploadByName_(p); break;
      case 'resume_upload': result = resumeUpload_(p); break;
      case 'complete_upload': result = completeUpload_(p); break;
      case 'file_info': result = fileInfo_(String(p.file_id || '')); break;
      case 'approve_and_move_pair': result = approveAndMovePair_(p); break;
      case 'download_chunk': result = downloadChunk_(p); break;
      case 'delete_test_file': result = deleteTestFile_(String(p.file_id || '')); break;
      default: throw new Error('Operasi tidak diizinkan');
    }
    return json_({ok: true, result: result});
  } catch (err) {
    // Filename reconciliation deliberately suppresses upstream Drive response bodies.
    const message = requestedAction === 'inspect_upload_by_name'
      ? 'Pemeriksaan Drive gagal; detail upstream disembunyikan'
      : String(err && err.message ? err.message : err);
    return json_({ok: false, error: message});
  }
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

function props_() { return PropertiesService.getScriptProperties(); }
function required_(key) {
  const v = props_().getProperty(key);
  if (!v) throw new Error('Script Property belum diatur: ' + key);
  return v;
}
function allowedFolder_(id) {
  const allowed = [required_('FOLDER_MENUNGGU'), required_('FOLDER_DISETUJUI'), required_('FOLDER_DITOLAK')];
  if (allowed.indexOf(id) < 0) throw new Error('Folder tidak termasuk allowlist');
  return id;
}
function verifyEnvelope_(env, payloadText, action) {
  // Kredensial khusus approval hanya dipasang pada Vercel Production.
  // GitHub Actions memakai DRIVE_BRIDGE_SECRET dan tidak dapat menandatangani pemindahan.
  const secret = action === 'approve_and_move_pair'
    ? required_('DRIVE_BRIDGE_APPROVAL_SECRET')
    : required_('DRIVE_BRIDGE_SECRET');
  if (action === 'approve_and_move_pair' && Utilities.newBlob(secret).getBytes().length < 32) {
    throw new Error('DRIVE_BRIDGE_APPROVAL_SECRET harus minimal 32 byte');
  }
  const ts = Number(env.timestamp || 0);
  const nonce = String(env.nonce || '');
  if (!Number.isFinite(ts) || Math.abs(Math.floor(Date.now()/1000) - ts) > 300) throw new Error('Timestamp kedaluwarsa');
  if (!/^[a-f0-9]{32}$/.test(nonce)) throw new Error('Nonce tidak valid');
  const msg = String(env.timestamp) + '\n' + nonce + '\n' + payloadText;
  const bytes = Utilities.computeHmacSha256Signature(msg, secret);
  const expected = bytes.map(b => ('0' + ((b + 256) % 256).toString(16)).slice(-2)).join('');
  const supplied = String(env.signature || '');
  if (!constantTimeEqual_(expected, supplied)) throw new Error('Signature tidak valid');
  const lock = LockService.getScriptLock();
  lock.waitLock(5000);
  try {
    const cache = CacheService.getScriptCache();
    const key = 'nonce_' + nonce;
    if (cache.get(key)) throw new Error('Permintaan terdeteksi sebagai replay');
    cache.put(key, '1', 600);
  } finally { lock.releaseLock(); }
}
function constantTimeEqual_(a, b) {
  if (a.length !== b.length) return false;
  let x = 0;
  for (let i=0; i<a.length; i++) x |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return x === 0;
}
function driveFetch_(url, options) {
  const opt = options || {};
  opt.headers = Object.assign({}, opt.headers || {}, {Authorization: 'Bearer ' + ScriptApp.getOAuthToken()});
  opt.muteHttpExceptions = true;
  const r = UrlFetchApp.fetch(url, opt);
  const code = r.getResponseCode();
  if (code < 200 || code >= 300) throw new Error('Google Drive API HTTP ' + code + ': ' + r.getContentText().slice(0, 500));
  return r;
}
function health_() {
  // Read-only preflight: verify the three configured My Drive folders and
  // confirm the upload destination can accept children. Never returns IDs.
  const definitions = [
    {key: 'menunggu', property: 'FOLDER_MENUNGGU'},
    {key: 'disetujui', property: 'FOLDER_DISETUJUI'},
    {key: 'ditolak', property: 'FOLDER_DITOLAK'}
  ];
  const ids = definitions.map(x => required_(x.property));
  if (new Set(ids).size !== ids.length) throw new Error('Konfigurasi ID folder harus unik');
  const folders = {};
  definitions.forEach((definition, index) => {
    const info = folderInfo_(ids[index]);
    folders[definition.key] = {
      name: info.name,
      mimeType: info.mimeType,
      canAddChildren: info.canAddChildren
    };
  });
  if (folders.menunggu.canAddChildren !== true) {
    throw new Error('Folder Menunggu-Review tidak memiliki izin menambahkan file');
  }
  return {status: 'ok', bridge: 'kantor-virtual-drive-v1', folders: folders};
}
function folderInfo_(id) {
  allowedFolder_(id);
  const url = API + '/' + encodeURIComponent(id) + '?fields=id,name,mimeType,capabilities(canAddChildren)';
  const f = JSON.parse(driveFetch_(url).getContentText());
  if (f.mimeType !== 'application/vnd.google-apps.folder') throw new Error('ID yang diberikan bukan folder');
  return {
    id: f.id,
    name: f.name,
    mimeType: f.mimeType,
    canAddChildren: Boolean(f.capabilities && f.capabilities.canAddChildren)
  };
}
/**
 * Read-only listing for one configured review folder.
 * Only the approved folder is exposed to this inventory operation.
 * Returns metadata only; it never changes Drive state or downloads file content.
 */
function listFolder_(p) {
  const folder = String(p.folder_id || '');
  if (folder !== required_('FOLDER_DISETUJUI')) {
    throw new Error('Inventaris hanya diizinkan untuk folder Disetujui');
  }
  const pageSize = Math.max(1, Math.min(1000, Number(p.page_size || 1000)));
  const pageToken = String(p.page_token || '');
  const q = "trashed = false and '" + folder + "' in parents";
  let url = API + '?q=' + encodeURIComponent(q) +
    '&pageSize=' + pageSize +
    '&spaces=drive' +
    '&orderBy=name' +
    '&fields=' + encodeURIComponent('nextPageToken,files(id,name,mimeType,size,md5Checksum,modifiedTime,parents,trashed)');
  if (pageToken) url += '&pageToken=' + encodeURIComponent(pageToken);
  const result = JSON.parse(driveFetch_(url).getContentText());
  const files = (result.files || []).map(function(f) {
    return {
      id: f.id, name: f.name, mime_type: f.mimeType,
      size: Number(f.size || 0), md5: f.md5Checksum || null,
      modified_time: f.modifiedTime || null,
      in_approved_folder: (f.parents || []).indexOf(folder) >= 0,
      trashed: Boolean(f.trashed)
    };
  });
  return {folder: 'Disetujui', files: files, next_page_token: result.nextPageToken || null};
}
function findUploadByKey_(folder, key) {
  const q = "trashed = false and '" + folder +
    "' in parents and appProperties has { key='kvp_idempotency_key' and value='" + key + "' }";
  const url = API + "?q=" + encodeURIComponent(q) +
    "&pageSize=10&spaces=drive&fields=files(id,name,mimeType,size,md5Checksum,parents,trashed,appProperties)";
  const result = JSON.parse(driveFetch_(url).getContentText());
  return result.files || [];
}

/** Read-only reconciliation; never clears reservations or changes Drive files. */
function inspectUpload_(p) {
  const key = String(p.idempotency_key || '').toLowerCase();
  if (!/^[a-f0-9]{64}$/.test(key)) throw new Error('Idempotency key tidak valid');
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const folder = required_('FOLDER_MENUNGGU');
    const pendingRaw = props_().getProperty('KVP_UPLOAD_PENDING_' + key);
    let pending = null;
    if (pendingRaw) {
      try { pending = JSON.parse(pendingRaw); }
      catch (err) { return {status: 'reservation_metadata_invalid', idempotency_key: key,
        reservation_present: true, matching_files: [], session_state: 'unknown_not_recorded'}; }
    }
    const files = findUploadByKey_(folder, key);
    const sessionRaw = props_().getProperty('KVP_UPLOAD_SESSION_' + key);
    let sessionStatus = {state: pending ? 'not_recorded' : 'not_applicable',
      next_offset: null, http_status: null};
    if (pending && sessionRaw) {
      try {
        const session = JSON.parse(sessionRaw);
        sessionStatus = probeResumableSession_(session.url, Number(pending.size));
      } catch (err) {
        sessionStatus = {state: 'unknown', next_offset: null, http_status: null};
      }
    }
    const matching = [];
    const conflicts = [];
    files.forEach(file => {
      const app = file.appProperties || {};
      const valid = Boolean(pending) &&
        file.name === pending.name && file.mimeType === pending.mime_type &&
        Number(file.size) === Number(pending.size) &&
        app.kvp_idempotency_key === key && app.kvp_sha256 === pending.sha256 &&
        app.kvp_md5 === pending.md5 &&
        String(file.md5Checksum || '').toLowerCase() === String(pending.md5 || '').toLowerCase() &&
        (file.parents || []).indexOf(folder) >= 0 && !file.trashed;
      const summary = {id: file.id, name: file.name, mime_type: file.mimeType,
        size: Number(file.size), md5: file.md5Checksum || null,
        sha256: app.kvp_sha256 || null, idempotency_key: app.kvp_idempotency_key || null,
        folder_match: (file.parents || []).indexOf(folder) >= 0, trashed: Boolean(file.trashed)};
      (valid ? matching : conflicts).push(summary);
    });
    let status;
    if (files.length > 1) status = 'duplicate_conflict';
    else if (files.length === 1 && matching.length === 1 && pending) status = 'verified_completed_pending';
    else if (files.length === 1) status = 'completed_file_conflict_or_unreserved';
    else if (pending) status = 'pending_no_completed_file_session_unknown';
    else status = 'no_reservation_no_completed_file';
    if (sessionStatus.state === 'completed' && matching.length === 1 && files.length === 1) {
      status = 'verified_completed_pending';
    }
    return {status, idempotency_key: key, reservation_present: Boolean(pending),
      reservation: pending, matching_files: matching, conflicting_files: conflicts,
      matching_file_count: matching.length, conflicting_file_count: conflicts.length,
      session_state: sessionStatus.state, next_offset: sessionStatus.next_offset,
      session_http_status: sessionStatus.http_status};
  } finally { lock.releaseLock(); }
}


/** Read-only lookup by exact reserved filename; returns status only, never Drive identifiers. */
function inspectUploadByName_(p) {
  const name = String(p.name || '');
  if (!name || name.length > 180 || name.indexOf('/') >= 0 || name.indexOf('\\') >= 0) {
    throw new Error('Nama file tidak valid');
  }

  // Take a short reservation snapshot under the lock, but do not hold the
  // script-wide lock while making remote Drive/session requests.
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  let selectedKey = '';
  let selectedRaw = '';
  try {
    const props = props_();
    const prefix = 'KVP_UPLOAD_PENDING_';
    const matches = [];
    props.getKeys().forEach(function(propertyKey) {
      if (propertyKey.indexOf(prefix) !== 0) return;
      const key = propertyKey.slice(prefix.length).toLowerCase();
      if (!/^[a-f0-9]{64}$/.test(key)) return;
      const raw = props.getProperty(propertyKey);
      if (!raw) return;
      try {
        const reservation = JSON.parse(raw);
        if (reservation && reservation.name === name) matches.push({key: key, raw: raw});
      } catch (ignored) {}
    });
    if (matches.length > 1) {
      return {status: 'multiple_matching_reservations', reservation_count: matches.length};
    }
    if (matches.length === 0) {
      return {status: 'no_matching_reservation', reservation_present: false};
    }
    selectedKey = matches[0].key;
    selectedRaw = matches[0].raw;
  } finally {
    lock.releaseLock();
  }

  const inspected = inspectUpload_({idempotency_key: selectedKey});

  // Revalidate the selection after inspection. If completion or another upload
  // changed the reservation set, do not present a potentially stale result.
  lock.waitLock(10000);
  try {
    const props = props_();
    const prefix = 'KVP_UPLOAD_PENDING_';
    const current = [];
    props.getKeys().forEach(function(propertyKey) {
      if (propertyKey.indexOf(prefix) !== 0) return;
      const key = propertyKey.slice(prefix.length).toLowerCase();
      if (!/^[a-f0-9]{64}$/.test(key)) return;
      const raw = props.getProperty(propertyKey);
      if (!raw) return;
      try {
        const reservation = JSON.parse(raw);
        if (reservation && reservation.name === name) current.push({key: key, raw: raw, reservation: reservation});
      } catch (ignored) {}
    });
    if (current.length !== 1 || current[0].key !== selectedKey || current[0].raw !== selectedRaw) {
      return {status: 'reservation_changed_during_inspection',
        reservation_present: current.length > 0, reservation_count: current.length};
    }

    const reservation = current[0].reservation || {};
    // Deliberately expose no file IDs, Drive metadata, hashes, or idempotency keys.
    return {
      status: inspected.status,
      reservation_present: Boolean(inspected.reservation_present),
      reservation: {
        name: String(reservation.name || ''),
        size: Number(reservation.size || 0),
        mime_type: String(reservation.mime_type || ''),
        created_at: String(reservation.created_at || '')
      },
      matching_file_count: Number(inspected.matching_file_count || 0),
      conflicting_file_count: Number(inspected.conflicting_file_count || 0),
      session_state: String(inspected.session_state || 'unknown'),
      next_offset: inspected.next_offset === null ? null : Number(inspected.next_offset),
      session_http_status: inspected.session_http_status === null ? null : Number(inspected.session_http_status)
    };
  } finally {
    lock.releaseLock();
  }
}

/**
 * Query Google Drive resumable session progress without uploading bytes.
 * 308 = active, 200/201 = completed, 404/410 = expired.
 * The session URL is never returned to the caller.
 */
function isGoogleResumableSessionUrl_(sessionUrl) {
  // Session URLs are bearer credentials. Never send the Apps Script OAuth token
  // to an arbitrary HTTPS host, even if ScriptProperties were corrupted.
  return typeof sessionUrl === 'string' &&
    /^https:\/\/www\.googleapis\.com\/upload\/drive\/v[0-9]+\/files(?:\?[^#\s]*)?$/i.test(sessionUrl);
}

function probeResumableSession_(sessionUrl, totalSize) {
  if (!isGoogleResumableSessionUrl_(sessionUrl) ||
      !Number.isSafeInteger(totalSize) || totalSize <= 0) {
    return {state: 'unknown', next_offset: null, http_status: null};
  }
  try {
    const response = UrlFetchApp.fetch(sessionUrl, {
      method: 'put',
      headers: {
        'Authorization': 'Bearer ' + ScriptApp.getOAuthToken(),
        'Content-Range': 'bytes */' + totalSize,
        'Content-Length': '0'
      },
      muteHttpExceptions: true,
      followRedirects: false
    });
    const status = response.getResponseCode();
    if (status === 308) {
      const headers = response.getAllHeaders() || {};
      const range = headers.Range || headers.range || '';
      if (!range) return {state: 'active', next_offset: 0, http_status: status};
      const match = String(range).match(/^bytes=0-(\d+)$/);
      if (!match) return {state: 'unknown', next_offset: null, http_status: status};
      const acknowledged = Number(match[1]) + 1;
      if (!Number.isSafeInteger(acknowledged) || acknowledged <= 0 || acknowledged >= totalSize) {
        return {state: 'unknown', next_offset: null, http_status: status};
      }
      return {state: 'active', next_offset: acknowledged, http_status: status};
    }
    if (status === 200 || status === 201) {
      return {state: 'completed', next_offset: totalSize, http_status: status};
    }
    if (status === 404 || status === 410) {
      return {state: 'expired', next_offset: null, http_status: status};
    }
    return {state: 'unknown', next_offset: null, http_status: status};
  } catch (err) {
    return {state: 'unknown', next_offset: null, http_status: null};
  }
}

/** Release a resumable URL only after a fresh positive active-session probe. */
function resumeUpload_(p) {
  const key = String(p.idempotency_key || '').toLowerCase();
  if (!/^[a-f0-9]{64}$/.test(key)) throw new Error('Idempotency key tidak valid');
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const pendingRaw = props_().getProperty('KVP_UPLOAD_PENDING_' + key);
    const sessionRaw = props_().getProperty('KVP_UPLOAD_SESSION_' + key);
    if (!pendingRaw || !sessionRaw) throw new Error('Reservasi atau sesi upload tidak tercatat; pemulihan otomatis ditolak');
    let pending, session;
    try {
      pending = JSON.parse(pendingRaw);
      session = JSON.parse(sessionRaw);
    } catch (err) {
      throw new Error('Metadata reservasi/sesi tidak valid; pemulihan ditolak');
    }
    if (!isGoogleResumableSessionUrl_(session.url)) throw new Error('URL sesi bukan endpoint Google Drive resumable yang diizinkan');
    const probe = probeResumableSession_(session.url, Number(pending.size));
    if (probe.state !== 'active' || !Number.isSafeInteger(probe.next_offset) ||
        probe.next_offset < 0 || probe.next_offset >= Number(pending.size)) {
      throw new Error('Sesi tidak terbukti aktif atau sudah selesai/kedaluwarsa; status=' + probe.state);
    }
    if (typeof session.url !== 'string' || !/^https:\/\//.test(session.url)) {
      throw new Error('URL sesi upload tidak valid');
    }
    return {
      status: 'active', upload_url: session.url, next_offset: probe.next_offset,
      size: Number(pending.size), name: pending.name, mime_type: pending.mime_type,
      sha256: pending.sha256, md5: pending.md5, idempotency_key: key
    };
  } finally { lock.releaseLock(); }
}

function createUpload_(p) {
  const folder = String(p.folder_id || '');
  if (folder !== required_('FOLDER_MENUNGGU')) throw new Error('Upload hanya diizinkan ke Menunggu-Review');
  const name = String(p.name || '');
  const size = Number(p.size || 0);
  const mime = String(p.mime_type || 'application/octet-stream');
  const key = String(p.idempotency_key || '').toLowerCase();
  const sha = String(p.sha256 || '').toLowerCase();
  const md5 = String(p.md5 || '').toLowerCase();
  if (!name || name.length > 180 || name.indexOf('/') >= 0) throw new Error('Nama file tidak valid');
  if (!Number.isSafeInteger(size) || size <= 0 || size > 200 * 1024 * 1024) throw new Error('Ukuran file tidak diizinkan (maksimum 200 MB)');
  if (!/^[a-f0-9]{64}$/.test(key) || !/^[a-f0-9]{64}$/.test(sha) || !/^[a-f0-9]{32}$/.test(md5)) throw new Error('Idempotency key/SHA-256/MD5 tidak valid');

  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const matches = findUploadByKey_(folder, key);
    if (matches.length > 1) throw new Error('Konflik: lebih dari satu file Drive memakai idempotency key yang sama');
    if (matches.length === 1) {
      const existing = matches[0];
      const app = existing.appProperties || {};
      if (existing.name !== name || existing.mimeType !== mime ||
          Number(existing.size) !== size || app.kvp_sha256 !== sha ||
          !existing.md5Checksum || existing.md5Checksum.toLowerCase() !== md5 ||
          app.kvp_md5 !== md5 ||
          (existing.parents || []).indexOf(folder) < 0 || existing.trashed) {
        throw new Error('Konflik idempotensi: artefak Drive yang ditemukan tidak cocok dengan nama, ukuran, MIME, atau SHA-256');
      }
      props_().deleteProperty('KVP_UPLOAD_PENDING_' + key);
      props_().deleteProperty('KVP_UPLOAD_SESSION_' + key);
      return {existing_file: {id: existing.id, md5Checksum: existing.md5Checksum || null}};
    }

    const pendingKey = 'KVP_UPLOAD_PENDING_' + key;
    if (props_().getProperty(pendingKey)) {
      throw new Error('Upload dengan idempotency key ini masih pending; rekonsiliasi Drive diperlukan sebelum retry');
    }

    // Reserve before creating the session so a crash in this gap cannot
    // open a second session on retry. A stale reservation is reconciled manually.
    props_().setProperty(pendingKey, JSON.stringify({
      name: name, size: size, mime_type: mime, sha256: sha, md5: md5,
      created_at: new Date().toISOString()
    }));
    const metadata = {
      name: name,
      parents: [folder],
      description: String(p.description || '').slice(0, 1000),
      appProperties: {
        kvp_idempotency_key: key,
        kvp_sha256: sha,
        kvp_md5: md5
      }
    };
    const r = UrlFetchApp.fetch(UPLOAD_API + '?uploadType=resumable&fields=id,name,md5Checksum,size,parents,trashed,appProperties', {
      method: 'post', contentType: 'application/json', payload: JSON.stringify(metadata),
      headers: {'Authorization': 'Bearer ' + ScriptApp.getOAuthToken(),
        'X-Upload-Content-Type': mime, 'X-Upload-Content-Length': String(size)}, muteHttpExceptions: true
    });
    const uploadCode = r.getResponseCode();
    if (uploadCode < 200 || uploadCode >= 300) {
      // A definitive 4xx response means Drive rejected session creation; no
      // resumable session was issued, so release this reservation for a safe retry.
      // Keep reservations on 5xx because the server outcome may be ambiguous.
      if (uploadCode >= 400 && uploadCode < 500) {
        props_().deleteProperty(pendingKey);
      }
      let diagnostic = '';
      try {
        const body = JSON.parse(r.getContentText());
        const apiError = body && body.error ? body.error : {};
        const reason = apiError.errors && apiError.errors[0] && apiError.errors[0].reason;
        const status = apiError.status;
        const message = typeof apiError.message === 'string'
          ? apiError.message.replace(/[\\r\\n\\t]+/g, ' ').slice(0, 240)
          : '';
        diagnostic = [reason, status, message].filter(Boolean).join(' | ');
      } catch (ignored) {}
      throw new Error('Gagal membuat sesi upload: HTTP ' + uploadCode +
        (diagnostic ? ' (' + diagnostic + ')' : ''));
    }
    const h = r.getAllHeaders();
    const location = h.Location || h.location;
    if (!location) throw new Error('Google Drive tidak mengembalikan upload session URL');

    // The resumable URL is a bearer credential. Keep a server-side copy for
    // status probing; never include it in inspect_upload responses.
    props_().setProperty('KVP_UPLOAD_SESSION_' + key, JSON.stringify({
      url: String(location), created_at: new Date().toISOString()
    }));
    return {upload_url: String(location)};
  } finally {
    lock.releaseLock();
  }
}
function completeUpload_(p) {
  const key = String(p.idempotency_key || '').toLowerCase();
  const sha = String(p.sha256 || '').toLowerCase();
  const md5 = String(p.md5 || '').toLowerCase();
  const fileId = String(p.file_id || '');
  if (!/^[a-f0-9]{64}$/.test(key) || !/^[a-f0-9]{64}$/.test(sha) ||
      !/^[a-f0-9]{32}$/.test(md5) || !fileId) {
    throw new Error('Referensi penyelesaian upload tidak valid');
  }
  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const fields = 'id,name,mimeType,size,parents,trashed,appProperties,md5Checksum';
    const file = JSON.parse(driveFetch_(API + '/' + encodeURIComponent(fileId) +
      '?fields=' + encodeURIComponent(fields)).getContentText());
    const app = file.appProperties || {};
    if (file.trashed || (file.parents || []).indexOf(required_('FOLDER_MENUNGGU')) < 0 ||
        app.kvp_idempotency_key !== key || app.kvp_sha256 !== sha ||
        app.kvp_md5 !== md5 || String(file.md5Checksum || '').toLowerCase() !== md5) {
      throw new Error('File hasil upload tidak cocok dengan identitas idempotensi');
    }
    const pendingKey = 'KVP_UPLOAD_PENDING_' + key;
    const pending = props_().getProperty(pendingKey);
    if (!pending) throw new Error('Reservasi upload tidak ditemukan; receipt tidak dapat dikomit');
    let metadata;
    try { metadata = JSON.parse(pending); }
    catch (err) { throw new Error('Metadata reservasi upload tidak valid; receipt ditolak'); }
    if (metadata.sha256 !== sha || metadata.md5 !== md5 || metadata.name !== file.name ||
        Number(metadata.size) !== Number(file.size) || metadata.mime_type !== file.mimeType) {
      throw new Error('Metadata reservasi upload tidak cocok dengan file hasil');
    }
    props_().deleteProperty(pendingKey);
    props_().deleteProperty('KVP_UPLOAD_SESSION_' + key);
    return {completed: true, file_id: fileId};
  } finally {
    lock.releaseLock();
  }
}

function fileInfo_(id) {
  if (!id) throw new Error('file_id wajib');
  const f = JSON.parse(driveFetch_(API + '/' + encodeURIComponent(id) + '?fields=id,name,parents,description,md5Checksum,size,trashed,mimeType').getContentText());
  const parents = f.parents || [];
  const allowed = [required_('FOLDER_MENUNGGU'), required_('FOLDER_DISETUJUI'), required_('FOLDER_DITOLAK')];
  if (!parents.some(x => allowed.indexOf(x) >= 0)) throw new Error('File berada di luar folder review yang diizinkan');
  return f;
}

function moveIntoApproved_(fileId, info, folderWaiting, folderApproved) {
  const parents = info.parents || [];
  if (parents.indexOf(folderApproved) >= 0) return false;
  if (parents.indexOf(folderWaiting) < 0) throw new Error('File tidak berada di Menunggu-Review atau Disetujui');
  const url = API + '/' + encodeURIComponent(fileId) +
    '?addParents=' + encodeURIComponent(folderApproved) +
    '&removeParents=' + encodeURIComponent(folderWaiting) +
    '&fields=id,parents';
  driveFetch_(url, {method: 'patch'});
  return true;
}
function approveAndMovePair_(p) {
  const contentId = String(p.content_id || '');
  const videoId = String(p.video_file_id || '');
  const manifestId = String(p.manifest_file_id || '');
  const expectedSha = String(p.sha256 || '').toLowerCase();
  if (!/^[A-Za-z0-9][A-Za-z0-9_-]{0,119}$/.test(contentId)) throw new Error('ID konten tidak valid');
  if (!videoId || !manifestId || videoId === manifestId) throw new Error('Referensi pasangan file tidak valid');
  if (!/^[a-f0-9]{64}$/.test(expectedSha)) throw new Error('SHA-256 tidak valid');

  const lock = LockService.getScriptLock();
  lock.waitLock(10000);
  try {
    const waiting = required_('FOLDER_MENUNGGU');
    const approved = required_('FOLDER_DISETUJUI');
    const video = fileInfo_(videoId);
    const companion = fileInfo_(manifestId);
    if (video.trashed || companion.trashed) throw new Error('File berada di tempat sampah');
    if (video.name !== contentId + '.mp4' || video.mimeType !== 'video/mp4') throw new Error('Nama atau MIME video tidak cocok dengan paket');
    if (companion.name !== contentId + '.json' || companion.mimeType !== 'application/json') throw new Error('Nama atau MIME JSON pendamping tidak cocok dengan paket');

    const videoParents = video.parents || [];
    const jsonParents = companion.parents || [];
    if (videoParents.indexOf(waiting) < 0 && videoParents.indexOf(approved) < 0) throw new Error('Video berada di luar folder review yang diizinkan');
    if (jsonParents.indexOf(waiting) < 0 && jsonParents.indexOf(approved) < 0) throw new Error('JSON pendamping berada di luar folder review yang diizinkan');

    const jsonText = driveFetch_(API + '/' + encodeURIComponent(manifestId) + '?alt=media').getContentText();
    const manifest = JSON.parse(jsonText);
    const videoRef = manifest.video || {};
    if (manifest.id !== contentId || manifest.stage !== 'ceo' || manifest.status !== 'waiting' ||
        videoRef.file_id !== videoId || String(videoRef.sha256 || '').toLowerCase() !== expectedSha) {
      throw new Error('Isi JSON pendamping tidak cocok dengan paket dan video yang disetujui');
    }
    if (String(video.md5Checksum || '').toLowerCase() !== String(videoRef.md5 || '').toLowerCase() && videoRef.md5) {
      throw new Error('MD5 video tidak cocok dengan JSON pendamping');
    }

    const videoMoved = moveIntoApproved_(videoId, video, waiting, approved);
    const manifestMoved = moveIntoApproved_(manifestId, companion, waiting, approved);
    const videoAfter = fileInfo_(videoId);
    const manifestAfter = fileInfo_(manifestId);
    if ((videoAfter.parents || []).indexOf(approved) < 0 || (manifestAfter.parents || []).indexOf(approved) < 0) {
      throw new Error('Verifikasi akhir pemindahan pasangan file gagal');
    }
    return {
      content_id: contentId,
      video_file_id: videoId,
      manifest_file_id: manifestId,
      destination: 'approved',
      video_moved: videoMoved,
      manifest_moved: manifestMoved,
      already_moved: !videoMoved && !manifestMoved
    };
  } finally {
    lock.releaseLock();
  }
}

function downloadChunk_(p) {
  const id = String(p.file_id || '');
  const f = fileInfo_(id);
  const size = Number(f.size || 0);
  const start = Number(p.start);
  const length = Number(p.length);
  if (!Number.isSafeInteger(start) || !Number.isSafeInteger(length) || start < 0 || length < 1 || length > 262144 || start >= size) throw new Error('Rentang unduhan tidak valid');
  const end = Math.min(size - 1, start + length - 1);
  const r = UrlFetchApp.fetch(API + '/' + encodeURIComponent(id) + '?alt=media', {
    headers: {'Authorization': 'Bearer ' + ScriptApp.getOAuthToken(), 'Range': 'bytes=' + start + '-' + end},
    muteHttpExceptions: true
  });
  if (r.getResponseCode() !== 206) throw new Error('Drive tidak mengembalikan partial content (HTTP ' + r.getResponseCode() + ')');
  return {data_b64: Utilities.base64Encode(r.getContent()), start: start, end: end};
}
function deleteTestFile_(id) {
  const f = fileInfo_(id);
  if (String(f.name || '').indexOf('__drive-test-') !== 0 || (f.parents || []).indexOf(required_('FOLDER_MENUNGGU')) < 0) {
    throw new Error('Penghapusan hanya untuk file uji berawalan __drive-test- di Menunggu-Review');
  }
  driveFetch_(API + '/' + encodeURIComponent(id), {method: 'delete'});
  return {deleted: true, id: id};
}

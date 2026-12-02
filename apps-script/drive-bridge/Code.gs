/**
 * Kantor Virtual Parenting — Drive Bridge
 * Deploy: Execute as ME; access ANYONE. Authentication uses HMAC + timestamp + nonce.
 * The bridge intentionally has NO operation to move files into/out of decision folders.
 */
const API = 'https://www.googleapis.com/drive/v3/files';
const UPLOAD_API = 'https://www.googleapis.com/upload/drive/v3/files';

function doPost(e) {
  try {
    const env = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    const payloadText = String(env.payload || '');
    verifyEnvelope_(env, payloadText);
    const p = JSON.parse(payloadText);
    let result;
    switch (p.action) {
      case 'health': result = {status: 'ok', bridge: 'kantor-virtual-drive-v1'}; break;
      case 'folder_info': result = folderInfo_(String(p.folder_id || '')); break;
      case 'create_upload': result = createUpload_(p); break;
      case 'file_info': result = fileInfo_(String(p.file_id || '')); break;
      case 'approval_activity': result = approvalActivity_(String(p.file_id || '')); break;
      case 'download_chunk': result = downloadChunk_(p); break;
      case 'delete_test_file': result = deleteTestFile_(String(p.file_id || '')); break;
      default: throw new Error('Operasi tidak diizinkan');
    }
    return json_({ok: true, result: result});
  } catch (err) {
    return json_({ok: false, error: String(err && err.message ? err.message : err)});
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
function verifyEnvelope_(env, payloadText) {
  const secret = required_('DRIVE_BRIDGE_SECRET');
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
function folderInfo_(id) {
  allowedFolder_(id);
  const url = API + '/' + encodeURIComponent(id) + '?fields=id,name,mimeType,capabilities(canAddChildren)';
  const f = JSON.parse(driveFetch_(url).getContentText());
  if (f.mimeType !== 'application/vnd.google-apps.folder') throw new Error('ID yang diberikan bukan folder');
  return {id: f.id, name: f.name, mimeType: f.mimeType};
}
function createUpload_(p) {
  const folder = String(p.folder_id || '');
  if (folder !== required_('FOLDER_MENUNGGU')) throw new Error('Upload hanya diizinkan ke Menunggu-Review');
  const name = String(p.name || '');
  const size = Number(p.size || 0);
  const mime = String(p.mime_type || 'application/octet-stream');
  if (!name || name.length > 180 || name.indexOf('/') >= 0) throw new Error('Nama file tidak valid');
  if (!Number.isSafeInteger(size) || size <= 0 || size > 200 * 1024 * 1024) throw new Error('Ukuran file tidak diizinkan (maksimum 200 MB)');
  const metadata = {name: name, parents: [folder], description: String(p.description || '').slice(0, 1000)};
  const r = UrlFetchApp.fetch(UPLOAD_API + '?uploadType=resumable&fields=id,name,md5Checksum,size,parents,trashed', {
    method: 'post', contentType: 'application/json', payload: JSON.stringify(metadata),
    headers: {'Authorization': 'Bearer ' + ScriptApp.getOAuthToken(),
      'X-Upload-Content-Type': mime, 'X-Upload-Content-Length': String(size)}, muteHttpExceptions: true
  });
  if (r.getResponseCode() < 200 || r.getResponseCode() >= 300) throw new Error('Gagal membuat sesi upload: HTTP ' + r.getResponseCode());
  const h = r.getAllHeaders();
  const location = h.Location || h.location;
  if (!location) throw new Error('Google Drive tidak mengembalikan upload session URL');
  return {upload_url: String(location)};
}
function fileInfo_(id) {
  if (!id) throw new Error('file_id wajib');
  const f = JSON.parse(driveFetch_(API + '/' + encodeURIComponent(id) + '?fields=id,name,parents,description,md5Checksum,size,trashed,mimeType,modifiedTime,lastModifyingUser(emailAddress,displayName)').getContentText());
  const parents = f.parents || [];
  const allowed = [required_('FOLDER_MENUNGGU'), required_('FOLDER_DISETUJUI'), required_('FOLDER_DITOLAK')];
  if (!parents.some(x => allowed.indexOf(x) >= 0)) throw new Error('File berada di luar folder review yang diizinkan');
  return f;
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

/**
 * Read ungrouped MOVE events for one review file. The bridge executes as its
 * deployment owner; isCurrentUser is meaningful only after that identity is
 * pinned to CEO_GOOGLE_EMAIL in Script Properties.
 */
function approvalActivity_(id) {
  if (!id) throw new Error('file_id wajib');
  const ceo = String(required_('CEO_GOOGLE_EMAIL')).trim().toLowerCase();
  const effective = String(Session.getEffectiveUser().getEmail() || '').trim().toLowerCase();
  if (!ceo || !effective || ceo !== effective) {
    throw new Error('Identitas pemilik Drive Bridge tidak cocok dengan akun CEO');
  }
  const response = DriveActivity.Activity.query({
    itemName: 'items/' + id,
    filter: 'detail.action_detail_case:MOVE',
    pageSize: 50,
    consolidationStrategy: {none: {}}
  });
  const activities = response.activities || [];
  const events = [];
  activities.forEach(function(activity) {
    (activity.actions || []).forEach(function(action) {
      const detail = action.detail || {};
      if (!detail.move) return;
      const actor = action.actor || (activity.actors || [])[0] || {};
      const user = actor.user && actor.user.knownUser;
      const target = action.target || (activity.targets || []).find(function(t) {
        return t.driveItem && t.driveItem.name === 'items/' + id;
      }) || {};
      if (!target.driveItem || target.driveItem.name !== 'items/' + id) return;
      events.push({
        actor_is_bridge_owner: Boolean(user && user.isCurrentUser),
        actor_person_name: user && user.personName ? user.personName : null,
        added_parents: (detail.move.addedParents || []).map(function(p) { var name = p.driveItem && p.driveItem.name ? String(p.driveItem.name) : ''; return name.indexOf('items/') === 0 ? name.substring(6) : (name || null); }).filter(Boolean),
        removed_parents: (detail.move.removedParents || []).map(function(p) { var name = p.driveItem && p.driveItem.name ? String(p.driveItem.name) : ''; return name.indexOf('items/') === 0 ? name.substring(6) : (name || null); }).filter(Boolean),
        timestamp: action.timestamp || activity.timestamp || null
      });
    });
  });
  return {bridge_owner_is_ceo: true, events: events};
}

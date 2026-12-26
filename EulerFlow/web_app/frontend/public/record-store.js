// Shared by the standalone file recorder and the EulerFlow web app.
(() => {
  let opening;
  function database() {
    return opening ??= new Promise((resolve, reject) => {
      const req = indexedDB.open('eulerflow-recordings', 1);
      req.onupgradeneeded = () => req.result.createObjectStore('media');
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }

  async function access(mode, action) {
    const db = await database();
    return new Promise((resolve, reject) => {
      const tx = db.transaction('media', mode);
      const request = action(tx.objectStore('media'));
      tx.oncomplete = () => resolve(request.result);
      tx.onabort = () => reject(tx.error);
    });
  }

  const range = id => IDBKeyRange.bound([id], [id, []]);
  function create(status) {
    const id = Date.now();
    let index = 0, pending = 0, failed = false, bytes = 0;
    function write(kind, blob, name = '') {
      if (failed || !blob.size) return;
      pending++;
      access('readwrite', store => store.add(blob, [id, kind, index++, name])).then(() => {
        bytes += blob.size;
        pending--;
        if (!failed) status((pending ? '写入中 · ' : '浏览器已存 · ') + (bytes / 1048576).toFixed(1) + ' MiB');
      }).catch(() => {
        failed = true;
        status('本地保存失败，请在关闭前手动下载');
      });
    }
    return { write };
  }

  async function list(container) {
    for (const link of container.querySelectorAll('a')) URL.revokeObjectURL(link.href);
    container.replaceChildren();
    const keys = await access('readonly', s => s.getAllKeys());
    const ids = [...new Set(keys.map(k => k[0]))].reverse();
    if (!ids.length) container.textContent = '此浏览器当前站点暂无录制备份';
    for (const id of ids) {
      const row = document.createElement('p');
      const parts = keys.filter(k => k[0] === id);
      const frames = parts.filter(k => k[1] === 'photo');
      const button = document.createElement('button');
      const remove = document.createElement('button');
      button.textContent = '加载下载链接';
      remove.textContent = '删除备份';
      const links = document.createElement('span');
      row.append(new Date(id).toLocaleString() + ' · 截图 ' + frames.length + ' 张 ', button, ' ', remove, links);
      container.append(row);
      remove.onclick = async () => {
        if (!confirm('删除这次录制在浏览器中的视频及截图备份？')) return;
        await access('readwrite', s => s.delete(range(id)));
        await list(container);
      };
      button.onclick = async () => {
        button.disabled = true;
        try {
          const data = await access('readonly', s => s.getAll(range(id)));
          function link(blob, name) {
            const a = document.createElement('a');
            a.href = URL.createObjectURL(blob);
            a.download = name;
            a.textContent = name;
            a.style.cssText = 'display:block;text-decoration:underline;overflow-wrap:anywhere;margin:6px 0';
            links.append(a);
          }
          const video = [];
          parts.forEach((key, i) => {
            if (key[1] === 'video') video.push(data[i]);
            else link(data[i], key[3]);
          });
          if (video.length) link(new Blob(video, {type:'video/webm'}), 'EulerFlow-' + id + '.webm');
        } catch {
          links.textContent = '读取失败，请刷新备份列表';
        }
      };
    }
  }
  window.eulerRecordings = {
    create,
    list: container => list(container).catch(() => { container.textContent = '浏览器存储不可用'; }),
  };
})();

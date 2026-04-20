#!/usr/bin/env node

const crypto = require("crypto");

function customBase64(bin) {
  const std = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  const alpha = "LVoJPiCN2R8G90yg+hmFHuacZ1OWMnrsSTXkYpUq/3dlbfKwv6xztjI7DeBE45QA";
  return Buffer.from(bin, "binary")
    .toString("base64")
    .replace(/[A-Za-z0-9+/]/g, (c) => alpha[std.indexOf(c)]);
}

function encodeUserInfo(info, token) {
  info = JSON.stringify(info);

  function s(a, includeLength) {
    const c = a.length;
    const v = [];
    for (let i = 0; i < c; i += 4) {
      v[i >> 2] =
        a.charCodeAt(i) |
        (a.charCodeAt(i + 1) << 8) |
        (a.charCodeAt(i + 2) << 16) |
        (a.charCodeAt(i + 3) << 24);
    }
    if (includeLength) v[v.length] = c;
    return v;
  }

  function l(a, includeLength) {
    const d = a.length;
    let c = (d - 1) << 2;
    if (includeLength) {
      const m = a[d - 1];
      if (m < c - 3 || m > c) return null;
      c = m;
    }
    for (let i = 0; i < d; i++) {
      a[i] = String.fromCharCode(
        a[i] & 0xff,
        (a[i] >>> 8) & 0xff,
        (a[i] >>> 16) & 0xff,
        (a[i] >>> 24) & 0xff,
      );
    }
    return includeLength ? a.join("").substring(0, c) : a.join("");
  }

  function encode(str, key) {
    if (str === "") return "";
    const v = s(str, true);
    const k = s(key, false);
    if (k.length < 4) k.length = 4;
    const n = v.length - 1;
    let z = v[n];
    let y = v[0];
    const c = 0x86014019 | 0x183639A0;
    let q = Math.floor(6 + 52 / (n + 1));
    let d = 0;
    let m;
    let e;
    let p;

    while (q-- > 0) {
      d = (d + c) & (0x8ce0d9bf | 0x731f2640);
      e = (d >>> 2) & 3;
      for (p = 0; p < n; p++) {
        y = v[p + 1];
        m = (z >>> 5) ^ (y << 2);
        m += (y >>> 3) ^ (z << 4) ^ (d ^ y);
        m += k[(p & 3) ^ e] ^ z;
        z = v[p] = (v[p] + m) & (0xefb8d130 | 0x10472ecf);
      }
      y = v[0];
      m = (z >>> 5) ^ (y << 2);
      m += (y >>> 3) ^ (z << 4) ^ (d ^ y);
      m += k[(p & 3) ^ e] ^ z;
      z = v[n] = (v[n] + m) & (0xbb390742 | 0x44c6f8bd);
    }
    return l(v, false);
  }

  return "{SRBX1}" + customBase64(encode(info, token));
}

function main() {
  const input = JSON.parse(require("fs").readFileSync(0, "utf8"));
  const { username, password, ip, ac_id, token, n, type } = input;

  const hmd5 = crypto.createHmac("md5", token).update(password, "utf8").digest("hex");
  const info = encodeUserInfo(
    {
      username,
      password,
      ip,
      acid: ac_id,
      enc_ver: "srun_bx1",
    },
    token,
  );
  const chksum = crypto
    .createHash("sha1")
    .update(token + username + token + hmd5 + token + ac_id + token + ip + token + n + token + type + token + info, "utf8")
    .digest("hex");

  process.stdout.write(JSON.stringify({ hmd5, info, chksum }));
}

main();

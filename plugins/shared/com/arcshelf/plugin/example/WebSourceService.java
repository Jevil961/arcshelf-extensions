package com.arcshelf.plugin.example;

import com.arcshelf.plugin.sdk.SourcePluginService;
import org.json.JSONArray;
import org.json.JSONObject;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Document;
import org.jsoup.nodes.Element;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/** Example-only network helper. No host credentials, cookies or files are accepted. */
public abstract class WebSourceService extends SourcePluginService {
    protected abstract String[] hosts();
    protected String referer() { return "https://" + hosts()[0] + "/"; }
    protected final String ua = "Mozilla/5.0 (Linux; Android 12; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/114.0.5735.196 Mobile Safari/537.36";
    protected String fetch(String target, String body) throws Exception {
        for (int redirect = 0; redirect < 6; redirect++) {
            if (Thread.currentThread().isInterrupted()) throw new InterruptedException();
            URI uri = new URI(target);
            String host = uri.getHost();
            if (!"https".equals(uri.getScheme()) || host == null || uri.getUserInfo() != null ||
                Arrays.stream(hosts()).noneMatch(h -> host.equals(h) || host.endsWith("." + h)))
                throw new IOException("插件请求了未声明的地址");
            for (InetAddress ip : InetAddress.getAllByName(host)) if (ip.isAnyLocalAddress() || ip.isLoopbackAddress() ||
                ip.isLinkLocalAddress() || ip.isSiteLocalAddress() || ip.isMulticastAddress()) throw new IOException("不允许访问本地网络");
            HttpURLConnection conn = (HttpURLConnection) uri.toURL().openConnection();
            try {
                conn.setInstanceFollowRedirects(false); conn.setConnectTimeout(8000); conn.setReadTimeout(18000);
                conn.setRequestProperty("User-Agent", ua); conn.setRequestProperty("Referer", referer());
                conn.setRequestProperty("X-Requested-With", "com.taoymall.taohuatan.bzmh");
                if (body != null) { conn.setRequestMethod("POST"); conn.setDoOutput(true);
                    conn.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
                    try (OutputStream out = conn.getOutputStream()) { out.write(body.getBytes(StandardCharsets.UTF_8)); } }
                int code = conn.getResponseCode();
                if (code >= 300 && code < 400) {
                    target = uri.resolve(conn.getHeaderField("Location")).toString(); if (code == 303) body = null; continue;
                }
                if (code != 200) throw new IOException("源站 HTTP " + code);
                ByteArrayOutputStream out = new ByteArrayOutputStream();
                try (InputStream input = conn.getInputStream()) {
                    byte[] buffer = new byte[32768]; int n;
                    while ((n = input.read(buffer)) >= 0) {
                        if (Thread.currentThread().isInterrupted()) throw new InterruptedException();
                        if (out.size() + n > 8 * 1024 * 1024) throw new IOException("网页内容过大"); out.write(buffer, 0, n);
                    }
                }
                String html = out.toString("UTF-8");
                if (html.contains("Just a moment") || html.contains("challenge-platform")) throw new IOException("源站需要人机验证，请稍后重试");
                return html;
            } finally { conn.disconnect(); }
        }
        throw new IOException("源站重定向过多");
    }
    protected Document document(String url) throws Exception { return Jsoup.parse(fetch(url, null), url); }
    protected JSONObject work(String id, String title, String cover) throws Exception {
        return new JSONObject().put("work_id", id).put("title", title).put("cover", cover)
            .put("author", "").put("description", "").put("tags", new JSONArray()).put("chapters", new JSONArray());
    }
    protected String meta(Document doc, String key) {
        Element e = doc.selectFirst("meta[property=\"" + key + "\"],meta[name=\"" + key + "\"]");
        return e == null ? "" : e.attr("content").trim();
    }
    protected String text(Document doc, String selector) { Element e = doc.selectFirst(selector); return e == null ? "" : e.text().trim(); }
    protected String encode(String s) throws Exception { return URLEncoder.encode(s, "UTF-8"); }
    protected String safeId(String id) {
        if (!id.matches("[A-Za-z0-9_-]{1,240}")) throw new IllegalArgumentException("无效的作品/章节编号"); return id;
    }
}

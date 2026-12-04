package com.arcshelf.extension.kuwo;

import com.arcshelf.plugin.sdk.SourcePluginService;
import org.json.*;
import java.net.*;
import java.io.*;
import java.util.*;
import java.util.regex.*;

/** A small JSON-source example: no HTML parser, Flutter or Python runtime. */
public final class KuwoService extends SourcePluginService {
    private JSONObject api(String path) throws Exception {
        HttpURLConnection conn = (HttpURLConnection) new URL("https://appi.kuwo.cn/novels/api/book" + path).openConnection();
        try {
            conn.setInstanceFollowRedirects(false); conn.setConnectTimeout(8000); conn.setReadTimeout(18000);
            conn.setRequestProperty("User-Agent", "Dalvik/2.1.0 (Linux; U; Android 8.0.0; LND-AL40)");
            if (conn.getResponseCode() != 200) throw new IOException("源站 HTTP " + conn.getResponseCode());
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            try (InputStream input = conn.getInputStream()) {
                byte[] buffer = new byte[32768]; int n;
                while ((n = input.read(buffer)) >= 0) {
                    if (Thread.currentThread().isInterrupted()) throw new InterruptedException();
                    if (bytes.size() + n > 8 * 1024 * 1024) throw new IOException("响应过大"); bytes.write(buffer, 0, n);
                }
            }
            JSONObject value = new JSONObject(bytes.toString("UTF-8"));
            if (value.optInt("code") != 200 || value.isNull("data")) throw new IOException("源站未返回完整数据");
            return value;
        } finally { conn.disconnect(); }
    }
    private String number(String id) { if (!id.matches("[0-9]{1,30}")) throw new IllegalArgumentException("编号无效"); return id; }
    private JSONObject work(JSONObject raw) throws Exception {
        String cover = raw.optString("cover_url"); if (cover.startsWith("http://")) cover = "https://" + cover.substring(7);
        return new JSONObject().put("work_id", raw.getString("book_id")).put("title", raw.getString("title"))
            .put("author", raw.optString("author_name")).put("cover", cover).put("description", raw.optString("intro"))
            .put("status", raw.optInt("status") == 50 ? "已完结" : "连载中")
            .put("tags", new JSONArray().put(raw.optString("category_name"))).put("chapters", new JSONArray());
    }
    @Override protected Object executeRequest(String source, String method, JSONObject args) throws Exception {
        if (!source.equals("kuwo")) throw new IllegalArgumentException("未知来源");
        switch (method) {
            case "search": {
                JSONObject response = api("/search?keyword=" + URLEncoder.encode(args.getString("query"), "UTF-8") + "&pi=" + Math.max(1, args.optInt("page", 1)) + "&ps=30");
                JSONArray data = response.getJSONArray("data"), result = new JSONArray();
                for (int i=0; i<data.length(); i++) result.put(work(data.getJSONObject(i))); return result;
            }
            case "work": {
                String id = number(args.getString("work_id")); JSONObject detail = api("/" + id).getJSONObject("data");
                JSONArray data = api("/" + id + "/chapters?paging=0").getJSONArray("data"), chapters = new JSONArray();
                Set<String> seen = new HashSet<>();
                for (int i=0; i<data.length(); i++) {
                    JSONObject c = data.getJSONObject(i); String cid = number(c.getString("chapter_id"));
                    if (!id.equals(c.getString("book_id")) || !seen.add(cid)) throw new IOException("目录包含重复或错误章节");
                    chapters.put(new JSONObject().put("chapter_id", id + "__" + cid).put("title", c.getString("chapter_title")).put("index", i));
                }
                if (chapters.length() == 0 || (detail.optInt("chapter_count") > 0 && detail.optInt("chapter_count") != chapters.length()) ||
                    (!detail.optString("new_chapter_id").isEmpty() && !seen.contains(detail.getString("new_chapter_id"))))
                    throw new IOException("源站目录不完整，请重试");
                return work(detail).put("chapters", chapters).put("chapter_count", chapters.length());
            }
            case "chapter": {
                String id = args.getString("chapter_id"); Matcher match = Pattern.compile("^([0-9]{1,30})__([0-9]{1,30})$").matcher(id);
                if (!match.matches()) throw new IllegalArgumentException("章节编号无效");
                JSONObject data = api("/" + match.group(1) + "/chapters/" + match.group(2)).getJSONObject("data");
                String text = data.getString("content").trim();
                if (text.contains("<p") || text.contains("<br")) text = android.text.Html.fromHtml(text, android.text.Html.FROM_HTML_MODE_LEGACY).toString().trim();
                int declared = data.optInt("words_count");
                if (text.isEmpty() || (declared > 100 && text.replaceAll("\\s+", "").length() < declared * 0.72)) throw new IOException("源站正文不完整或仅返回预览");
                if (data.has("chapter_id") && !match.group(2).equals(data.getString("chapter_id"))) throw new IOException("源站章节不一致");
                return new JSONObject().put("chapter_id", id).put("content_type", "novel").put("text", text);
            }
            default: throw new IllegalArgumentException("此源没有发现接口，请使用关键词搜索");
        }
    }
}

package com.arcshelf.extension.baozi;

import com.arcshelf.plugin.example.WebSourceService;
import org.json.*;
import org.jsoup.Jsoup;
import org.jsoup.nodes.*;
import java.util.*;
import java.util.regex.*;

public final class BaoziService extends WebSourceService {
    private static final String BASE = "https://appcn.baozimh.com/baozimhapp";
    @Override protected String[] hosts() { return new String[]{"baozimh.com", "baozicdn.com", "bzcdn.net", "bzmgcn.com", "dzmanga.com", "doubaocdn.com"}; }
    @Override protected String referer() { return "https://appcn.baozimh.com/"; }
    private String cover(String id) { return "https://s.baozicdn.com/baozimhapp/cover/" + id + ".jpg?w=285&h=375"; }
    @Override protected Object executeRequest(String source, String method, JSONObject args) throws Exception {
        if (!source.equals("baozi")) throw new IllegalArgumentException("未知来源");
        switch (method) {
            case "search":
                if (args.optInt("page", 1) > 1) return new JSONArray();
                return cards(document(BASE + "/search?q=" + encode(args.getString("query"))));
            case "discover":
                int page = Math.max(1, args.optInt("page", 1));
                return cards(document(BASE + "/classify?type=all&region=all&state=all&filter=*&page=" + page));
            case "work": return detail(safeId(args.getString("work_id")));
            case "chapter": return chapter(safeId(args.getString("chapter_id")));
            default: throw new IllegalArgumentException("不支持的操作");
        }
    }
    private JSONArray cards(Document doc) throws Exception {
        JSONArray rows = new JSONArray(); Set<String> seen = new HashSet<>();
        Pattern pat = Pattern.compile("call_page['\"]\\s*,\\s*\\[\\s*['\"]comic['\"]\\s*,\\s*['\"]([^'\"]+)");
        for (Element e : doc.select("[onclick]")) {
            Matcher m = pat.matcher(e.attr("onclick")); if (!m.find()) continue;
            String id = m.group(1); if (!seen.add(id)) continue;
            String title = e.attr("title"); if (title.isEmpty()) title = e.attr("aria-label");
            if (title.isEmpty()) title = e.text(); if (title.isEmpty()) title = id;
            rows.put(work(id, title, cover(id)));
        }
        return rows;
    }
    private JSONObject detail(String id) throws Exception {
        Document doc = document(BASE + "/comic/" + id);
        String title = meta(doc, "og:novel:book_name");
        if (title.isEmpty()) title = doc.title().replaceAll("\\s*-\\s*包子漫[画畫].*$", "").trim();
        JSONObject result = work(id, title, cover(id)).put("author", meta(doc, "og:novel:author"))
            .put("description", meta(doc, "description")).put("status", meta(doc, "og:novel:status"));
        Pattern pat = Pattern.compile("call_page['\"]\\s*,\\s*\\[\\s*['\"]chapter['\"]\\s*,\\s*['\"][^'\"]+['\"]\\s*,\\s*['\"]?(\\d+)['\"]?\\s*,\\s*['\"]?(\\d+)");
        Map<String, JSONObject> rows = new TreeMap<>((a, b) -> {
            String[] x = a.split("_"), y = b.split("_");
            int order = Long.compare(Long.parseLong(x[0]), Long.parseLong(y[0]));
            return order == 0 ? Long.compare(Long.parseLong(x[1]), Long.parseLong(y[1])) : order;
        });
        for (Element e : doc.select("[onclick]")) {
            Matcher m = pat.matcher(e.attr("onclick")); if (!m.find()) continue;
            String key = m.group(1) + "_" + m.group(2);
            if (rows.containsKey(key) && !e.hasClass("comics-chapters__item")) continue;
            rows.put(key, new JSONObject().put("chapter_id", id + "__" + key).put("title", e.text().isEmpty() ? "第" + m.group(2) + "话" : e.text()));
        }
        JSONArray chapters = new JSONArray(); int index = 0;
        for (JSONObject row : rows.values()) chapters.put(row.put("index", index++));
        if (chapters.length() == 0) throw new IllegalStateException("源站没有返回完整目录");
        return result.put("chapters", chapters).put("chapter_count", chapters.length());
    }
    private JSONObject chapter(String id) throws Exception {
        Matcher slot = Pattern.compile("^(.+)__(\\d+)_(\\d+)$").matcher(id);
        if (!slot.matches()) throw new IllegalArgumentException("无效章节编号");
        String url = BASE + "/comic/chapter/" + slot.group(1) + "/" + slot.group(2) + "_" + slot.group(3) + ".html";
        Document doc = document(url); doc.select("noscript,script").remove();
        JSONArray assets = new JSONArray(); Set<String> seen = new LinkedHashSet<>();
        for (Element img : doc.select("img,amp-img")) for (String attr : new String[]{"data-src", "data-original", "src"}) {
            String image = img.attr(attr); if (image.startsWith("//")) image = "https:" + image;
            if (!image.contains("/scomic/")) continue;
            URIHelper.validateImage(image, hosts());
            if (seen.add(image)) assets.put(imageAsset(image, assets.length()));
            break;
        }
        if (assets.length() == 0) throw new IllegalStateException("源站章节未返回图片");
        return new JSONObject().put("chapter_id", id).put("content_type", "comic").put("assets", assets);
    }
    private JSONObject imageAsset(String original, int index) throws Exception {
        LinkedHashSet<String> urls = new LinkedHashSet<>();
        Matcher cdn = Pattern.compile("^https://s(\\d+)\\.(?:baozicdn\\.com|bzcdn\\.net)/(scomic/.+)$").matcher(original);
        if (cdn.matches()) {
            String shard = cdn.group(1), path = cdn.group(2);
            // These are the source reader's public regional CDNs. The default
            // CDN can redirect to a node whose TLS is unavailable locally.
            urls.add("https://s" + shard + ".baozimh.com/" + path);
            urls.add("https://s" + shard + "-dpa1-cnhk.bzcdn.net/" + path);
            urls.add(original);
            urls.add("https://s" + shard + ".baozicdn.com/" + path);
            urls.add("https://s" + shard + "-rsa1-usla.bzcdn.net/" + path);
        } else urls.add(original);
        Iterator<String> it = urls.iterator(); String primary = it.next();
        JSONArray fallbacks = new JSONArray();
        while (it.hasNext()) fallbacks.put(it.next());
        return new JSONObject().put("url", primary).put("sort", index).put("fallback_urls", fallbacks);
    }
    private static class URIHelper {
        static void validateImage(String raw, String[] hosts) throws Exception {
            java.net.URI uri = new java.net.URI(raw); String host = uri.getHost();
            if (!"https".equals(uri.getScheme()) || host == null || Arrays.stream(hosts).noneMatch(h -> host.equals(h) || host.endsWith("." + h)))
                throw new IllegalArgumentException("无效图片地址");
        }
    }
}

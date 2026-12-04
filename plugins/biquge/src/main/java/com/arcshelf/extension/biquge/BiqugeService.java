package com.arcshelf.extension.biquge;

import com.arcshelf.plugin.example.WebSourceService;
import org.json.*;
import org.jsoup.Jsoup;
import org.jsoup.nodes.*;
import java.net.URI;
import java.util.*;
import java.util.regex.*;

public final class BiqugeService extends WebSourceService {
    private static final String BASE = "https://www.xbqg09.com";
    @Override protected String[] hosts() { return new String[]{"xbqg09.com"}; }
    @Override protected Object executeRequest(String source, String method, JSONObject args) throws Exception {
        if (!source.equals("biqugetop")) throw new IllegalArgumentException("未知来源");
        switch (method) {
            case "search":
                if (args.optInt("page", 1) > 1) return new JSONArray();
                return cards(Jsoup.parse(fetch(BASE + "/search/", "searchkey=" + encode(args.getString("query"))), BASE));
            case "discover":
                if (args.optInt("page", 1) > 1) return new JSONArray();
                return cards(document(BASE + "/"));
            case "work": return detail(safeId(args.getString("work_id")));
            case "chapter": return chapter(safeId(args.getString("chapter_id")));
            default: throw new IllegalArgumentException("不支持的操作");
        }
    }
    private JSONArray cards(Document doc) throws Exception {
        JSONArray rows = new JSONArray(); Set<String> seen = new HashSet<>();
        for (Element a : doc.select("a[href]")) {
            Matcher match = Pattern.compile("^/(\\d+)/?$").matcher(URI.create(a.absUrl("href")).getPath());
            if (!match.matches() || a.text().trim().isEmpty()) continue;
            String id = match.group(1); if (!seen.add(id)) continue;
            Element img = a.selectFirst("img"); if (img == null && a.parent() != null) img = a.parent().selectFirst("img");
            String cover = img == null ? "" : img.absUrl(img.hasAttr("data-src") ? "data-src" : "src");
            rows.put(work(id, a.text().trim(), cover));
        }
        return rows;
    }
    private JSONObject detail(String id) throws Exception {
        if (!id.matches("\\d+")) throw new IllegalArgumentException("无效书籍编号");
        String url = BASE + "/" + id + "/"; Document doc = document(url);
        String title = meta(doc, "og:novel:book_name"); if (title.isEmpty()) title = text(doc, "h1");
        String cover = meta(doc, "og:image"); if (!cover.isEmpty()) cover = URI.create(url).resolve(cover).toString();
        JSONObject result = work(id, title, cover).put("author", meta(doc, "og:novel:author"))
            .put("description", text(doc, ".desc.m-desc,.detail-box .desc"));
        JSONArray chapters = new JSONArray(); Set<String> seenChapters = new HashSet<>(), visited = new HashSet<>();
        for (int page = 0; page < 80; page++) {
            if (!visited.add(url)) throw new IllegalStateException("目录分页循环");
            org.jsoup.select.Elements groups = doc.select(".section-list");
            Element container = groups.isEmpty() ? null : groups.last();
            if (container == null) throw new IllegalStateException("目录内容缺失");
            for (Element a : container.select("a[href]")) {
                Matcher match = Pattern.compile("^/" + id + "/(\\d+)\\.html$").matcher(URI.create(a.absUrl("href")).getPath());
                if (!match.matches()) continue;
                String chapterId = id + "__" + match.group(1);
                if (seenChapters.add(chapterId)) chapters.put(new JSONObject().put("chapter_id", chapterId).put("title", a.text()).put("index", chapters.length()));
            }
            String next = "";
            for (Element a : doc.select(".index-container a.index-container-btn")) if (a.text().contains("下一页")) next = a.absUrl("href");
            if (next.isEmpty()) {
                if (chapters.length() == 0) throw new IllegalStateException("目录为空");
                return result.put("chapters", chapters).put("chapter_count", chapters.length());
            }
            URI parsed = URI.create(next);
            if (!parsed.getPath().startsWith("/" + id + "/")) throw new IllegalStateException("目录分页地址异常");
            url = next; doc = document(url);
        }
        throw new IllegalStateException("目录超过分页上限，未返回残缺目录");
    }
    private JSONObject chapter(String id) throws Exception {
        Matcher m = Pattern.compile("^(\\d+)__(\\d+)$").matcher(id);
        if (!m.matches()) throw new IllegalArgumentException("无效章节编号");
        String book = m.group(1), chapter = m.group(2), url = BASE + "/" + book + "/" + chapter + ".html";
        StringBuilder body = new StringBuilder(); Set<String> visited = new HashSet<>();
        for (int page = 0; page < 30; page++) {
            if (!visited.add(url)) throw new IllegalStateException("正文分页循环");
            Document doc = document(url); Element content = doc.selectFirst("#content");
            if (content == null) throw new IllegalStateException("正文缺失");
            content.select("script,style,.ads,.ad").remove(); content.select("br").append("\\n");
            String fragment = content.wholeText().trim();
            if (fragment.isEmpty()) throw new IllegalStateException("正文分页为空");
            if (body.length() > 0) body.append("\n\n"); body.append(fragment.replace("\\n", "\n"));
            String next = "";
            for (Element a : doc.select("a[href]")) if (a.text().trim().contains("下一页")) {
                String value = a.absUrl("href"); String path = URI.create(value).getPath();
                if (!path.matches("/" + book + "/" + chapter + "_\\d+\\.html")) throw new IllegalStateException("正文分页地址异常");
                next = value; break;
            }
            if (next.isEmpty()) return new JSONObject().put("chapter_id", id).put("content_type", "novel").put("text", body.toString());
            url = next;
        }
        throw new IllegalStateException("正文超过分页上限，未返回残缺章节");
    }
}

package com.arcshelf.extension.readingtools;

import android.os.Handler;
import android.os.Looper;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.util.Base64;
import com.arcshelf.plugin.sdk.FeaturePluginService;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import java.util.regex.Pattern;
import java.util.zip.CRC32;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/** Offline sample: no INTERNET permission, original text is never modified. */
public final class ReadingToolsService extends FeaturePluginService {
    @Override protected JSONObject executeAction(String action, JSONObject parameters, JSONObject context, Progress progress) throws Exception {
        String text = context.optString("text", "");
        if (!action.startsWith("file.") && !action.startsWith("image.") && text.trim().isEmpty()) throw new IllegalArgumentException("请先输入文字，或从小说阅读器打开此工具");
        if (text.length() > 120000) throw new IllegalArgumentException("文字超过 12 万字符，请分段处理");
        progress.update(.1, "正在读取文字");
        String title = context.optString("title", "阅读摘录");
        if (title.isBlank()) title = "阅读摘录";
        JSONObject result = new JSONObject();
        switch(action) {
            case "file.text": {
                byte[] bytes=readFile(context,progress);
                String encoding=parameters.optString("encoding","UTF-8");
                if(!encoding.equals("UTF-8")&&!encoding.equals("GB18030"))throw new IllegalArgumentException("不支持此编码");
                String value;
                try {value=java.nio.charset.Charset.forName(encoding).newDecoder().decode(java.nio.ByteBuffer.wrap(bytes)).toString();}
                catch(java.nio.charset.CharacterCodingException e){throw new IllegalArgumentException("文件编码不匹配，请切换 UTF-8 或 GB18030 后重试");}
                if(value.startsWith("\ufeff"))value=value.substring(1);
                if(value.length()>200000)throw new IllegalArgumentException("文字超过 20 万字符，请选择较小的文件");
                result.put("title","提取的文字").put("text",value);break;
            }
            case "file.sha256": {
                byte[] hash=java.security.MessageDigest.getInstance("SHA-256").digest(readFile(context,progress));
                StringBuilder digest=new StringBuilder();for(byte b:hash)digest.append(String.format(Locale.ROOT,"%02x",b&255));
                result.put("title","文件 SHA-256").put("text",digest.toString());break;
            }
            case "image.info": {
                byte[] bytes=readFile(context,progress);android.graphics.BitmapFactory.Options options=new android.graphics.BitmapFactory.Options();options.inJustDecodeBounds=true;
                android.graphics.BitmapFactory.decodeByteArray(bytes,0,bytes.length,options);
                if(options.outWidth<=0||options.outHeight<=0)throw new IllegalArgumentException("无法识别此图片，请选择 PNG、JPEG 或 WebP");
                result.put("title","图片信息").put("items",new JSONArray().put("编码宽度  "+options.outWidth+" px").put("编码高度  "+options.outHeight+" px").put("格式  "+options.outMimeType).put("文件大小  "+bytes.length+" bytes"));break;
            }
            case "text.deduplicate": {
                java.util.LinkedHashSet<String> seen=new java.util.LinkedHashSet<>();
                for(String line:text.split("\\R",-1)){progress.checkCancelled();seen.add(line);}
                result.put("title","逐行去重结果").put("text",String.join("\n",seen));break;
            }
            case "note.capture":
                if(text.length()>100000) throw new IllegalArgumentException("笔记超过 10 万字符，请分段保存");
                result.put("title", title).put("text", "摘录已交给 ArcShelf 保存")
                    .put("note", new JSONObject().put("text", text)); break;
            case "text.statistics":
                int count=text.codePointCount(0,text.length());
                long chinese=text.codePoints().filter(c -> Character.UnicodeScript.of(c)==Character.UnicodeScript.HAN).count();
                long paragraphs=Pattern.compile("\\n\\s*\\n").splitAsStream(text.trim()).count();
                result.put("title", "文字统计").put("items", new JSONArray()
                    .put("字符（含空白）  "+count).put("汉字  "+chinese)
                    .put("段落  "+paragraphs).put("行数  "+countLines(text))
                    .put("阅读时间约  "+Math.max(1,(int)Math.ceil(count/400.0))+" 分钟（按每分钟 400 字估算）")); break;
            case "text.clean":
                String cleaned=text.replace("\r\n","\n").replace('\r','\n').replace('\u00a0',' ')
                    .replaceAll("[\\t ]+\\n", "\n").replaceAll("\\n{3,}", "\n\n").trim();
                result.put("title", "清理后的文字").put("text", cleaned); break;
            case "text.replace":
                String find=parameters.optString("find", "");
                if(find.isEmpty()) throw new IllegalArgumentException("查找文字不能为空");
                String replacement=parameters.optString("replacement", "");
                // Bound the expansion before constructing the new String.
                int matches=0, cursor=0, at;
                while((at=text.indexOf(find,cursor))>=0) {matches++;cursor=at+find.length();progress.checkCancelled();}
                if((long)text.length()+(long)matches*(replacement.length()-find.length())>200000) throw new IllegalArgumentException("替换后的文字过长，请缩短替换内容");
                result.put("title", "替换结果 · "+matches+" 处").put("text", text.replace(find,replacement)); break;
            case "text.outline":
                JSONArray headings=new JSONArray();
                Pattern chapter=Pattern.compile("^(第[零〇一二三四五六七八九十百千万两0-9]+[章回节卷部篇].*|[序楔][章子].*|后记.*|番外.*|#{1,6}\\s+.+)$");
                for(String line:text.split("\\R")) {
                    progress.checkCancelled();String value=line.trim();
                    if(value.length()<=200 && chapter.matcher(value).matches()) {
                        if(headings.length()>=1000) throw new IllegalArgumentException("目录超过 1000 项，请分段提取");
                        headings.put(value);
                    }
                }
                result.put("title", "提取目录 · "+headings.length()+" 项").put("items", headings)
                    .put("text", headings.length()==0?"没有找到章回或 Markdown 标题。此工具仅识别你提供的文字。":"");break;
            case "convert.markdown":
                result.put("title", "Markdown 已生成").put("attachment", attachment("ArcShelf-excerpt.md", "text/markdown", ("# "+title+"\n\n"+text).getBytes(StandardCharsets.UTF_8)));break;
            case "convert.epub":
                result.put("title", "EPUB 已生成").put("attachment", attachment("ArcShelf-excerpt.epub", "application/epub+zip", epub(title,text,progress)));break;
            case "speech.read":
                if(text.length()>6000) throw new IllegalArgumentException("单次朗读最多 6000 字，请选择较短片段");
                speak(text, progress);result.put("title", "朗读完成");break;
            default: throw new IllegalArgumentException("没有此功能，请更新插件");
        }
        progress.checkCancelled();return result;
    }
    static int countLines(String text) {
        int count = 0;
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c == '\n') count++;
            else if (c == '\r') {
                count++;
                if (i + 1 < text.length() && text.charAt(i + 1) == '\n') i++;
            }
        }
        if (!text.isEmpty()) {
            char last = text.charAt(text.length() - 1);
            if (last != '\n' && last != '\r') count++;
        }
        return count;
    }
    private byte[] readFile(JSONObject context,Progress progress)throws Exception {
        JSONObject file=context.optJSONObject("file");if(file==null)throw new IllegalArgumentException("请先选择文件");
        android.net.Uri uri=android.net.Uri.parse(file.getString("uri"));
        if(!"content".equals(uri.getScheme()))throw new IllegalArgumentException("文件授权无效，请重新选择");
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        try(java.io.InputStream in=getContentResolver().openInputStream(uri)){
            if(in==null)throw new IllegalArgumentException("无法打开文件");byte[] buffer=new byte[8192];int n;
            while((n=in.read(buffer))>=0){progress.checkCancelled();if(out.size()+n>1024*1024)throw new IllegalArgumentException("文件超过 1 MB");out.write(buffer,0,n);}
        }
        return out.toByteArray();
    }
    private static JSONObject attachment(String name,String mime,byte[] bytes) throws Exception {
        if(bytes.length>1024*1024) throw new IllegalArgumentException("生成文件超过 1 MB，请分段导出");
        return new JSONObject().put("name",name).put("mime",mime).put("base64",Base64.encodeToString(bytes,Base64.NO_WRAP));
    }
    private static String xml(String value) {
        StringBuilder out=new StringBuilder();
        value.codePoints().filter(c -> c==9||c==10||c==13||(c>=32&&c<=0xd7ff)||(c>=0xe000&&c<=0xfffd)||(c>=0x10000&&c<=0x10ffff)).forEach(out::appendCodePoint);
        return out.toString().replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("\"","&quot;").replace("'","&apos;");
    }
    private static void entry(ZipOutputStream zip,String name,String text) throws Exception {
        ZipEntry entry=new ZipEntry(name);entry.setTime(0);zip.putNextEntry(entry);zip.write(text.getBytes(StandardCharsets.UTF_8));zip.closeEntry();
    }
    public static byte[] epub(String title,String text,Progress progress) throws Exception {
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        try(ZipOutputStream zip=new ZipOutputStream(bytes)) {
            byte[] mime="application/epub+zip".getBytes(StandardCharsets.US_ASCII);CRC32 crc=new CRC32();crc.update(mime);
            ZipEntry first=new ZipEntry("mimetype");first.setMethod(ZipEntry.STORED);first.setSize(mime.length);first.setCompressedSize(mime.length);first.setCrc(crc.getValue());first.setTime(0);
            zip.putNextEntry(first);zip.write(mime);zip.closeEntry();
            entry(zip,"META-INF/container.xml","<?xml version=\"1.0\"?><container version=\"1.0\" xmlns=\"urn:oasis:names:tc:opendocument:xmlns:container\"><rootfiles><rootfile full-path=\"EPUB/package.opf\" media-type=\"application/oebps-package+xml\"/></rootfiles></container>");
            String safeTitle=xml(title), id="urn:uuid:"+UUID.randomUUID();
            entry(zip,"EPUB/package.opf","<?xml version=\"1.0\" encoding=\"UTF-8\"?><package xmlns=\"http://www.idpf.org/2007/opf\" version=\"3.0\" unique-identifier=\"book-id\"><metadata xmlns:dc=\"http://purl.org/dc/elements/1.1/\"><dc:identifier id=\"book-id\">"+id+"</dc:identifier><dc:title>"+safeTitle+"</dc:title><dc:language>zh-CN</dc:language><meta property=\"dcterms:modified\">"+java.time.Instant.now().truncatedTo(java.time.temporal.ChronoUnit.SECONDS)+"</meta></metadata><manifest><item id=\"nav\" href=\"nav.xhtml\" properties=\"nav\" media-type=\"application/xhtml+xml\"/><item id=\"text\" href=\"text.xhtml\" media-type=\"application/xhtml+xml\"/></manifest><spine><itemref idref=\"text\"/></spine></package>");
            entry(zip,"EPUB/nav.xhtml","<?xml version=\"1.0\"?><html xmlns=\"http://www.w3.org/1999/xhtml\" xmlns:epub=\"http://www.idpf.org/2007/ops\"><head><title>目录</title></head><body><nav epub:type=\"toc\"><ol><li><a href=\"text.xhtml\">"+safeTitle+"</a></li></ol></nav></body></html>");
            StringBuilder body=new StringBuilder("<?xml version=\"1.0\" encoding=\"UTF-8\"?><html xmlns=\"http://www.w3.org/1999/xhtml\"><head><title>"+safeTitle+"</title></head><body><h1>"+safeTitle+"</h1>");
            for(String line:text.split("\\R",-1)) {progress.checkCancelled();body.append("<p>").append(xml(line)).append("</p>");}
            entry(zip,"EPUB/text.xhtml",body.append("</body></html>").toString());
        }
        return bytes.toByteArray();
    }
    private void speak(String text,Progress progress) throws Exception {
        Handler main=new Handler(Looper.getMainLooper());AtomicReference<TextToSpeech> engine=new AtomicReference<>();
        CountDownLatch ready=new CountDownLatch(1);AtomicInteger init=new AtomicInteger(TextToSpeech.ERROR);
        try {
            main.post(() -> engine.set(new TextToSpeech(getApplicationContext(),status -> {init.set(status);ready.countDown();})));
            if(!ready.await(15,TimeUnit.SECONDS)||init.get()!=TextToSpeech.SUCCESS) throw new IllegalStateException("系统朗读引擎不可用，请在 Android 设置中安装或启用文字转语音引擎");
            TextToSpeech tts=engine.get();
            if(tts.setLanguage(text.codePoints().anyMatch(c -> Character.UnicodeScript.of(c)==Character.UnicodeScript.HAN)?Locale.SIMPLIFIED_CHINESE:Locale.getDefault())<0) throw new IllegalStateException("系统朗读引擎缺少此语言，请在 Android 文字转语音设置中下载语音数据");
            int limit=Math.min(3500,TextToSpeech.getMaxSpeechInputLength()-1), offset=0;
            while(offset<text.length()) {
                progress.checkCancelled();int end=Math.min(offset+limit,text.length());
                if(end<text.length()&&Character.isHighSurrogate(text.charAt(end-1)))end--;
                String chunk=text.substring(offset,end);String id=UUID.randomUUID().toString();CountDownLatch done=new CountDownLatch(1);AtomicInteger failure=new AtomicInteger();
                tts.setOnUtteranceProgressListener(new UtteranceProgressListener(){public void onStart(String u){} public void onDone(String u){if(id.equals(u))done.countDown();}public void onError(String u){if(id.equals(u)){failure.set(1);done.countDown();}}});
                if(tts.speak(chunk,TextToSpeech.QUEUE_FLUSH,null,id)==TextToSpeech.ERROR) throw new IllegalStateException("无法启动系统朗读，请检查语音设置");
                while(!done.await(250,TimeUnit.MILLISECONDS))progress.checkCancelled();
                if(failure.get()!=0)throw new IllegalStateException("系统朗读失败，请检查语音数据");
                offset=end;progress.update((double)offset/text.length(),"正在朗读");
            }
        } finally {
            main.post(() -> {TextToSpeech value=engine.get();if(value!=null){value.stop();value.shutdown();}});
        }
    }
}

package com.arcshelf.extension.readingtools;
import static org.junit.Assert.*;
import com.arcshelf.plugin.sdk.FeaturePluginService;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;
import javax.xml.parsers.DocumentBuilderFactory;
import org.json.JSONObject;
import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

@RunWith(RobolectricTestRunner.class) @Config(sdk=28)
public class ReadingToolsTest {
    private ReadingToolsService tool;
    private final FeaturePluginService.Progress progress=new FeaturePluginService.Progress(){public void update(double v,String s){}public void checkCancelled(){}};
    @Before public void setup(){tool=Robolectric.buildService(ReadingToolsService.class).create().get();}
    @After public void cleanup(){tool.onDestroy();}
    private JSONObject run(String id,String text,JSONObject p)throws Exception{return tool.executeAction(id,p,new JSONObject().put("text",text),progress);}
    @Test public void literalReplacePreservesOriginal()throws Exception {
        assertEquals("文$1🙂",run("text.replace","文.*🙂",new JSONObject().put("find",".*").put("replacement","$1")).getString("text"));
        assertThrows(IllegalArgumentException.class,()->run("text.replace","原文",new JSONObject().put("find","")));
    }
    @Test public void cleanAndOutline()throws Exception {
        assertEquals("甲\n\n乙",run("text.clean"," 甲  \r\n\r\n\r\n乙 ",new JSONObject()).getString("text"));
        assertEquals(3,run("text.outline","第一章 开始\n正文\n第2章 随后\n## Markdown",new JSONObject()).getJSONArray("items").length());
    }
    @Test public void statisticsCountCodepoints()throws Exception {
        assertTrue(run("text.statistics","甲🙂",new JSONObject()).getJSONArray("items").getString(0).endsWith("2"));
    }
    @Test public void lineCountsPreserveCrLfAndTrailingBreakSemantics()throws Exception {
        assertEquals(0,ReadingToolsService.countLines(""));
        assertEquals(1,ReadingToolsService.countLines("甲🙂"));
        assertEquals(1,ReadingToolsService.countLines("\n"));
        assertEquals(1,ReadingToolsService.countLines("甲\r\n"));
        assertEquals(2,ReadingToolsService.countLines("甲\r\n\r\n"));
        assertEquals(4,ReadingToolsService.countLines("甲\r乙\n丙\r\n丁"));
        assertEquals("行数  4",run("text.statistics","甲\r乙\n丙\r\n丁",new JSONObject()).getJSONArray("items").getString(3));
    }
    @Test public void notesEffectContainsExactText()throws Exception {
        assertEquals("我的笔记🙂",run("note.capture","我的笔记🙂",new JSONObject()).getJSONObject("note").getString("text"));
    }
    @Test public void deduplicatePreservesFirstLeadingEmptyLine()throws Exception {
        assertEquals("\n原文",run("text.deduplicate","\n原文\n原文\n",new JSONObject()).getString("text"));
    }
    @Test public void epubIsValidXmlAndStoredMimetype()throws Exception {
        byte[] bytes=ReadingToolsService.epub("<&书名🙂>","原文 & <tag>\n第二段🙂\u0001",progress);
        Map<String,byte[]> entries=new HashMap<>();
        try(ZipInputStream in=new ZipInputStream(new ByteArrayInputStream(bytes))) {
            ZipEntry e=in.getNextEntry();assertEquals("mimetype",e.getName());assertEquals(ZipEntry.STORED,e.getMethod());
            assertEquals("application/epub+zip",new String(in.readAllBytes(),StandardCharsets.UTF_8));
            while((e=in.getNextEntry())!=null)entries.put(e.getName(),in.readAllBytes());
        }
        assertEquals(4,entries.size());
        for(byte[] xml:entries.values())DocumentBuilderFactory.newInstance().newDocumentBuilder().parse(new ByteArrayInputStream(xml));
        assertTrue(new String(entries.get("EPUB/text.xhtml"),StandardCharsets.UTF_8).contains("第二段🙂"));
    }
    @Test public void rejectsEmptyAndExpandedOutput()throws Exception {
        assertThrows(IllegalArgumentException.class,()->run("convert.epub","",new JSONObject()));
        assertThrows(IllegalArgumentException.class,()->run("text.replace","a".repeat(100000),new JSONObject().put("find","a").put("replacement","long")));
    }
}

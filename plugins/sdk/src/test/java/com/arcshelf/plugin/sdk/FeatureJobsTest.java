package com.arcshelf.plugin.sdk;

import static org.junit.Assert.*;
import android.os.ParcelFileDescriptor;
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import org.json.JSONObject;
import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowBinder;

@RunWith(RobolectricTestRunner.class) @Config(sdk=28)
public class FeatureJobsTest {
    public static class Tool extends FeaturePluginService {
        volatile int observedUid;
        protected JSONObject executeAction(String action,JSONObject p,JSONObject c,Progress progress)throws Exception {
            if(action.equals("wait")) {while(true){progress.checkCancelled();Thread.sleep(10);}}
            return new JSONObject().put("text", c.optString("text"));
        }
    }
    private Tool tool;
    @Before public void setup(){tool=Robolectric.buildService(Tool.class).create().get();ShadowBinder.setCallingUid(10401);}
    @After public void cleanup(){tool.onDestroy();ShadowBinder.reset();}
    @SuppressWarnings("unchecked") private JSONObject rpc(String method,JSONObject args)throws Exception {
        // Robolectric's reliable-pipe shadow does not stream worker bytes. The
        // provider transport is also exercised on an Android emulator.
        var field=SourcePluginService.class.getDeclaredField("requestUid");field.setAccessible(true);
        ThreadLocal<Integer> uid=(ThreadLocal<Integer>)field.get(tool);uid.set(android.os.Binder.getCallingUid());
        try{return new JSONObject().put("ok",true).put("data",tool.executeRequest("feature",method,args));}
        catch(Exception e){return new JSONObject().put("ok",false).put("error",e.getMessage());}
        finally{uid.remove();}
    }
    @Test public void startPollRoundtrip()throws Exception {
        JSONObject start=rpc("start",new JSONObject().put("action","echo").put("context",new JSONObject().put("text","原文🙂")));
        assertTrue(start.getBoolean("ok"));String id=start.getJSONObject("data").getString("job_id");JSONObject value=null;
        for(int i=0;i<100;i++){value=rpc("poll",new JSONObject().put("job_id",id)).getJSONObject("data");if(value.getString("state").equals("completed"))break;Thread.sleep(10);}
        assertEquals("原文🙂",value.getJSONObject("result").getString("text"));
    }
    @Test public void jobOwnedByCallingUid()throws Exception {
        String id=rpc("start",new JSONObject().put("action","wait")).getJSONObject("data").getString("job_id");
        ShadowBinder.setCallingUid(10402);assertFalse(rpc("poll",new JSONObject().put("job_id",id)).getBoolean("ok"));
        assertFalse(rpc("cancel",new JSONObject().put("job_id",id)).getBoolean("ok"));
        ShadowBinder.setCallingUid(10401);assertEquals("cancelled",rpc("cancel",new JSONObject().put("job_id",id)).getJSONObject("data").getString("state"));
    }
    @Test public void cancellationCannotBecomeCompleted()throws Exception {
        String id=rpc("start",new JSONObject().put("action","wait")).getJSONObject("data").getString("job_id");
        rpc("cancel",new JSONObject().put("job_id",id));Thread.sleep(50);
        assertEquals("cancelled",rpc("poll",new JSONObject().put("job_id",id)).getJSONObject("data").getString("state"));
    }
    @Test public void rejectsInvalidTimeoutAndAction()throws Exception {
        assertFalse(rpc("start",new JSONObject().put("action","echo").put("timeout_seconds",301)).getBoolean("ok"));
        assertFalse(rpc("start",new JSONObject().put("action","../escape")).getBoolean("ok"));
    }
    @Test public void acceptsLargerTextWithoutBinderPayload()throws Exception {
        assertTrue(rpc("start",new JSONObject().put("action","echo").put("context",new JSONObject().put("text","文".repeat(40000)))).getBoolean("ok"));
    }
    @Test public void deadlineCancelsWithoutHostPolling()throws Exception {
        String id=rpc("start",new JSONObject().put("action","wait").put("timeout_seconds",10)).getJSONObject("data").getString("job_id");
        Thread.sleep(10200);
        assertEquals("cancelled",rpc("poll",new JSONObject().put("job_id",id)).getJSONObject("data").getString("state"));
    }
}

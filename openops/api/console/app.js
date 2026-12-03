
(function(){
  "use strict";
  var config=null, accessToken=null, selectedId=null, selectedRun=null, runs=[];
  var $=function(id){return document.getElementById(id);};
  function showNotice(message,isError){$("notice").textContent=message;$("notice").classList.toggle("error",!!isError);}
  function randomString(){
    var bytes=new Uint8Array(32);crypto.getRandomValues(bytes);
    var binary="";for(var i=0;i<bytes.length;i++)binary+=String.fromCharCode(bytes[i]);
    return btoa(binary).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
  }
  async function challenge(verifier){
    var data=new TextEncoder().encode(verifier);
    var digest=await crypto.subtle.digest("SHA-256",data);
    var bytes=new Uint8Array(digest),binary="";
    for(var i=0;i<bytes.length;i++)binary+=String.fromCharCode(bytes[i]);
    return btoa(binary).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
  }
  function setSignedIn(value){
    $("authState").textContent=value?"Authenticated session":"Not signed in";
    $("loginBtn").classList.toggle("hidden",!!value);
    $("logoutBtn").classList.toggle("hidden",!value);
    ["createBtn","dryBtn","refreshBtn"].forEach(function(id){$(id).disabled=!value;});
    $("verifyBtn").disabled=!value||!selectedId;
  }
  function errorMessage(data){return data && (data.detail || (data.error&&data.error.message)) || "Request failed";}
  async function api(path,options){
    options=options||{};
    options.headers=options.headers||{};
    options.headers.Authorization="Bearer "+accessToken;
    if(options.body)options.headers["Content-Type"]="application/json";
    var response=await fetch(path,options);
    var data=null;
    try{data=await response.json();}catch(_){}
    if(response.status===401){accessToken=null;setSignedIn(false);throw new Error("Your session expired. Sign in again.");}
    if(!response.ok)throw new Error(errorMessage(data)+" (HTTP "+response.status+")");
    return data;
  }
  function badgeClass(state){
    if(state==="SUCCEEDED")return "pill good";
    if(state==="AWAITING_APPROVAL"||state==="EXECUTING"||state==="APPROVED")return "pill warn";
    if(state==="FAILED"||state==="TIMED_OUT"||state==="BLOCKED"||state==="REJECTED")return "pill bad";
    return "pill";
  }
  function el(tag,cls,text){
    var node=document.createElement(tag);
    if(cls)node.className=cls;
    if(text!==undefined)node.textContent=text;
    return node;
  }
  function renderRuns(){
    var host=$("runList");host.replaceChildren();
    if(!runs.length){host.appendChild(el("div","empty","No executions found for this tenant."));return;}
    runs.forEach(function(run){
      var button=el("button","run"+(run.id===selectedId?" selected":""));
      button.type="button";
      var strong=el("strong","",run.action+" · "+run.id);
      var meta=el("small");
      meta.appendChild(el("span","",run.environment+" · "+run.actor));
      meta.appendChild(el("span",badgeClass(run.state),run.state));
      button.append(strong,meta);
      button.addEventListener("click",function(){selectRun(run.id);});
      host.appendChild(button);
    });
  }
  function renderMetrics(){
    $("countPending").textContent=runs.filter(function(r){return r.state==="AWAITING_APPROVAL";}).length;
    $("countFailed").textContent=runs.filter(function(r){return r.state==="FAILED"||r.state==="TIMED_OUT";}).length;
    $("countSucceeded").textContent=runs.filter(function(r){return r.state==="SUCCEEDED";}).length;
  }
  async function refreshRuns(){
    runs=await api("/runs");renderRuns();renderMetrics();
    if(selectedId){var found=runs.find(function(r){return r.id===selectedId;});if(found)await selectRun(selectedId,false);}
  }
  function setText(id,value){$(id).textContent=value===undefined||value===null?"—":String(value);}
  function showAction(id,visible){$(id).classList.toggle("hidden",!visible);}
  function renderDetail(run){
    selectedRun=run;$("detailEmpty").classList.add("hidden");$("detailBody").classList.remove("hidden");
    $("statePill").className=badgeClass(run.state);$("statePill").textContent=run.state;
    setText("dId",run.id);setText("dActor",run.actor);setText("dAction",run.action);setText("dEnv",run.environment);
    setText("dRisk",run.risk&&run.risk.level);setText("dApproval",run.plan&&run.plan.approval_required);
    $("dPolicy").textContent=JSON.stringify(run.policy||{},null,2);
    $("dRiskJson").textContent=JSON.stringify(run.risk||{},null,2);
    $("dResult").textContent=JSON.stringify({payload:run.payload||{},plan:run.plan||{},result:run.result||{}},null,2);
    showAction("approveBtn",run.state==="AWAITING_APPROVAL");
    showAction("rejectBtn",run.state==="AWAITING_APPROVAL");
    showAction("cancelBtn",run.state==="AWAITING_APPROVAL"||run.state==="FAILED"||run.state==="TIMED_OUT");
    showAction("retryBtn",run.state==="FAILED"||run.state==="TIMED_OUT");
    showAction("recoverBtn",run.state==="EXECUTING");
    $("verifyBtn").disabled=false;
  }
  async function selectRun(id,refreshList){
    selectedId=id;var run=await api("/runs/"+encodeURIComponent(id));
    renderDetail(run);if(refreshList!==false)renderRuns();
    var events=await api("/runs/"+encodeURIComponent(id)+"/audit");
    var host=$("auditList");host.replaceChildren();
    if(!events.length)host.appendChild(el("div","empty","No audit events."));
    events.forEach(function(item){
      var node=el("div","event");
      node.appendChild(el("b","",item.event+" · "+item.actor));
      node.appendChild(el("small","",item.timestamp||""));
      node.appendChild(el("small","",JSON.stringify(item.metadata||{})));
      host.appendChild(node);
    });
    $("verifyResult").textContent="Audit chain verification has not been run for this selection.";
  }
  async function decision(action,body){
    if(!selectedId)return;
    try{
      await api("/runs/"+encodeURIComponent(selectedId)+"/"+action,{
        method:"POST",body:body?JSON.stringify(body):undefined
      });
      showNotice("Action submitted. Refreshing execution state.",false);
      await refreshRuns();
      await selectRun(selectedId);
    }catch(e){showNotice(e.message,true);}
  }
  async function login(){
    if(!config)throw new Error("OIDC console configuration is incomplete.");
    var verifier=randomString(),state=randomString(),codeChallenge=await challenge(verifier);
    sessionStorage.setItem("nabadgate.pkce.verifier",verifier);
    sessionStorage.setItem("nabadgate.pkce.state",state);
    var url=new URL(config.authorization_endpoint);
    url.searchParams.set("client_id",config.client_id);
    url.searchParams.set("redirect_uri",config.redirect_uri);
    url.searchParams.set("response_type","code");
    url.searchParams.set("scope",config.scope||"openid profile");
    url.searchParams.set("state",state);
    url.searchParams.set("code_challenge",codeChallenge);
    url.searchParams.set("code_challenge_method","S256");
    if(config.audience)url.searchParams.set("audience",config.audience);
    window.location.assign(url.toString());
  }
  async function exchangeCode(code,state){
    var expected=sessionStorage.getItem("nabadgate.pkce.state");
    var verifier=sessionStorage.getItem("nabadgate.pkce.verifier");
    sessionStorage.removeItem("nabadgate.pkce.state");
    sessionStorage.removeItem("nabadgate.pkce.verifier");
    if(!expected||!verifier||state!==expected)throw new Error("OIDC state validation failed. Start sign-in again.");
    var form=new URLSearchParams();
    form.set("grant_type","authorization_code");form.set("client_id",config.client_id);
    form.set("code",code);form.set("redirect_uri",config.redirect_uri);form.set("code_verifier",verifier);
    var response=await fetch(config.token_endpoint,{
      method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded"},body:form.toString()
    });
    var data=await response.json();
    if(!response.ok||!data.access_token)throw new Error("OIDC token exchange failed. Confirm the public SPA client and token endpoint CORS settings.");
    accessToken=data.access_token;
    history.replaceState(null,"",config.redirect_uri);
    setSignedIn(true);
    showNotice("Signed in. API permissions and tenant isolation are enforced by NabadGate.",false);
    await refreshRuns();
  }
  async function start(){
    setSignedIn(false);
    try{
      var response=await fetch("/auth/config");
      if(!response.ok)throw new Error("Configure the OIDC console variables before enabling the console.");
      config=await response.json();
      var params=new URLSearchParams(window.location.search);
      if(params.get("error"))throw new Error("OIDC sign-in failed: "+params.get("error"));
      if(params.get("code"))await exchangeCode(params.get("code"),params.get("state"));
    }catch(e){showNotice(e.message,true);}
  }
  $("loginBtn").addEventListener("click",function(){login().catch(function(e){showNotice(e.message,true);});});
  $("logoutBtn").addEventListener("click",function(){accessToken=null;runs=[];selectedId=null;selectedRun=null;setSignedIn(false);renderRuns();renderMetrics();$("detailBody").classList.add("hidden");$("detailEmpty").classList.remove("hidden");$("auditList").replaceChildren();showNotice("Signed out. The access token was cleared from page memory.",false);});
  $("refreshBtn").addEventListener("click",function(){refreshRuns().catch(function(e){showNotice(e.message,true);});});
  $("createBtn").addEventListener("click",async function(){
    try{
      var payload=JSON.parse($("payload").value);
      var key=crypto.randomUUID();
      var run=await api("/runs",{method:"POST",headers:{"Idempotency-Key":key},body:JSON.stringify({action:$("action").value,payload:payload,environment:$("environment").value,source:"nabadgate-console"})});
      selectedId=run.id;await refreshRuns();await selectRun(run.id);
      showNotice("Execution request created.",false);
    }catch(e){showNotice(e.message,true);}
  });
  $("dryBtn").addEventListener("click",async function(){
    try{
      var payload=JSON.parse($("payload").value);
      var key=crypto.randomUUID();
      var run=await api("/dry-runs",{method:"POST",headers:{"Idempotency-Key":key},body:JSON.stringify({action:$("action").value,payload:payload,environment:$("environment").value,source:"nabadgate-console"})});
      selectedId=run.id;await refreshRuns();await selectRun(run.id);
      showNotice("Dry run saved. No action was executed.",false);
    }catch(e){showNotice(e.message,true);}
  });
  $("approveBtn").addEventListener("click",function(){decision("approve");});
  $("rejectBtn").addEventListener("click",function(){var reason=window.prompt("Reason for rejection:","Rejected by approver");if(reason!==null)decision("reject",{reason:reason});});
  $("cancelBtn").addEventListener("click",function(){if(window.confirm("Cancel this execution?"))decision("cancel");});
  $("retryBtn").addEventListener("click",function(){if(window.confirm("Retry this execution? The receiver must deduplicate the Idempotency-Key."))decision("retry");});
  $("recoverBtn").addEventListener("click",function(){if(window.confirm("Mark this stale execution as timed out?"))decision("recover");});
  $("verifyBtn").addEventListener("click",async function(){
    try{var result=await api("/runs/"+encodeURIComponent(selectedId)+"/audit/verify");$("verifyResult").textContent=result.verified===true?"Audit chain verified.":result.verified===false?"Audit chain verification FAILED.":result.reason||"Verification unavailable."; }
    catch(e){$("verifyResult").textContent=e.message;}
  });
  start();
})();

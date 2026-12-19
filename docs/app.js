(() => {
  const $ = (id) => document.getElementById(id);
  const authView = $("authView"), appView = $("appView"), notice = $("authNotice");
  let mode = "login";
  const demoChats = {
    foxy: {name:"Foxy Assistant", avatar:"🦊", cls:"avatar-fox", messages:[
      ["in","Hey! Welcome to FoxChat. This is a local preview, so you can explore the interface. ✨"],
      ["out","This looks great!"],
      ["in","Messages stay in this browser preview. Real messaging needs the online server."]
    ]},
    alex: {name:"Alex (sample)", avatar:"A", cls:"avatar-blue", messages:[
      ["in","Hey! Let's test FoxChat."],["out","Sure, this is only a local preview."],["in","The real cross-location chat needs the backend online."]
    ]}
  };
  function toast(message){const el=$("toast");el.textContent=message;el.hidden=false;clearTimeout(toast.timer);toast.timer=setTimeout(()=>el.hidden=true,3200);}
  function setMode(next){mode=next;const signup=mode==="signup";$("loginTab").classList.toggle("active",!signup);$("signupTab").classList.toggle("active",signup);$("formTitle").textContent=signup?"Create your FoxID":"Welcome back";$("formSubtitle").textContent=signup?"One account to start your FoxChat journey.":"Sign in to continue to FoxChat.";$("formNote").textContent=signup?"Choose a username and a strong password.":"Use your FoxID to sign in.";$("submitText").textContent=signup?"Create preview account":"Continue";$("password").autocomplete=signup?"new-password":"current-password";notice.hidden=true;}
  $("loginTab").addEventListener("click",()=>setMode("login"));$("signupTab").addEventListener("click",()=>setMode("signup"));
  $("authForm").addEventListener("submit",e=>{e.preventDefault();notice.textContent="Preview only: FoxID is not connected. No account was created and your details were not sent or saved. Never enter a real password here.";notice.hidden=false;});
  $("togglePassword").addEventListener("click",e=>{const p=$("password"),show=p.type==="password";p.type=show?"text":"password";e.currentTarget.textContent=show?"Hide":"Show";});
  $("videoLandButton").addEventListener("click",()=>{notice.textContent="VideoLand sign-in is planned, but it has not been connected yet.";notice.hidden=false;});
  $("languageButton").addEventListener("click",e=>{e.currentTarget.textContent=e.currentTarget.textContent==="EN"?"FA":"EN";toast("Persian translation is planned; this preview remains in English.");});
  $("previewLaunch").addEventListener("click",()=>{authView.classList.add("hidden");appView.classList.remove("hidden");});
  $("backButton").addEventListener("click",()=>{appView.classList.add("hidden");authView.classList.remove("hidden");});
  $("logoutButton").addEventListener("click",()=>{appView.classList.add("hidden");authView.classList.remove("hidden");});
  const pages=["chats","stories","reels","contacts","videoland","profile","settings"];
  function showPage(page){pages.forEach(p=>$(p+"Page").classList.toggle("hidden",p!==page));document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.page===page));$("pageTitle").textContent=({chats:"Messages",stories:"Stories",reels:"Reels",contacts:"Contacts",videoland:"VideoLand",profile:"My profile",settings:"Settings"})[page];}
  document.querySelectorAll(".nav-item").forEach(b=>b.addEventListener("click",()=>showPage(b.dataset.page)));
  function renderChat(key){const chat=demoChats[key];if(!chat)return;$("activeName").textContent=chat.name;$("activeAvatar").textContent=chat.avatar;$("activeAvatar").className="avatar "+chat.cls;const area=$("messages");area.innerHTML='<div class="date-divider"><span>Today · Preview</span></div>';chat.messages.forEach(([dir,msg])=>{const row=document.createElement("div");row.className="message-row"+(dir==="out"?" own":"");const wrap=document.createElement("div");wrap.className="bubble-wrap";if(dir==="in"){const av=document.createElement("div");av.className="avatar small-avatar "+chat.cls;av.textContent=chat.avatar;row.append(av);const sender=document.createElement("span");sender.className="sender";sender.textContent=chat.name;wrap.append(sender);}const bubble=document.createElement("div");bubble.className="bubble";bubble.textContent=msg;const time=document.createElement("time");time.textContent="Just now";wrap.append(bubble,time);row.append(wrap);area.append(row);});area.scrollTop=area.scrollHeight;document.querySelectorAll(".conversation").forEach(b=>b.classList.toggle("selected",b.dataset.chat===key));$("messageInput").focus();}
  document.querySelectorAll(".conversation[data-chat]").forEach(b=>b.addEventListener("click",()=>renderChat(b.dataset.chat)));
  $("messageForm").addEventListener("submit",e=>{e.preventDefault();const input=$("messageInput"),value=input.value.trim();if(!value)return;const row=document.createElement("div");row.className="message-row own";const wrap=document.createElement("div");wrap.className="bubble-wrap";const bubble=document.createElement("div");bubble.className="bubble";bubble.textContent=value;const time=document.createElement("time");time.textContent="Just now";wrap.append(bubble,time);row.append(wrap);$("messages").append(row);input.value="";$("messages").scrollTop=$("messages").scrollHeight;toast("Added to this local preview only.");});
  $("newChatButton").addEventListener("click",()=>toast("New chats will work after FoxID and the messaging server are connected."));
  $("attachButton").addEventListener("click",()=>toast("Attachments are not available in this preview."));
  $("chatInfoButton").addEventListener("click",()=>toast("This is a sample conversation. No real user is connected."));
  $("chatSearch").addEventListener("input",e=>{const q=e.target.value.toLowerCase();document.querySelectorAll(".conversation[data-chat]").forEach(b=>b.classList.toggle("hidden",!b.textContent.toLowerCase().includes(q)));});
  $("contactSearch").addEventListener("input",e=>{const q=e.target.value.toLowerCase();document.querySelectorAll(".contact-card").forEach(c=>c.classList.toggle("hidden",!c.dataset.name.toLowerCase().includes(q)));});
  document.querySelectorAll("[data-contact]").forEach(b=>b.addEventListener("click",()=>{showPage("chats");const name=b.dataset.contact;if(name==="Alex")renderChat("alex");else renderChat("foxy");toast("Opened a sample conversation.");}));

  $("storyForm").addEventListener("submit",e=>{e.preventDefault();const input=$("storyText"),value=input.value.trim();if(!value)return;const card=document.createElement("button");card.type="button";card.className="story-card story-violet";card.dataset.story=value;card.innerHTML='<span class="story-ring"><span class="story-avatar">F</span></span><strong>Your story</strong><small>Just now · Preview</small>';$("storyStrip").prepend(card);input.value="";toast("Your text story was added to this browser preview.");});
  document.addEventListener("click",e=>{const story=e.target.closest("[data-story]");if(story){const viewer=$("storyViewer");$("storyViewerText").textContent=story.dataset.story;viewer.classList.remove("hidden");story.classList.add("seen");}const like=e.target.closest("[data-reel-like]");if(like){const active=like.classList.toggle("active"),count=like.querySelector("span");count.textContent=String(Number(count.textContent)+(active?1:-1));like.firstChild.textContent=active?"♥ ":"♡ ";}const save=e.target.closest("[data-reel-save]");if(save){save.classList.toggle("saved");save.textContent=save.classList.contains("saved")?"✓ Saved":"▱ Save";}});
  $("closeStory").addEventListener("click",()=>$("storyViewer").classList.add("hidden"));
  $("saveProfile").addEventListener("click",()=>{$("profileName").textContent=$("displayName").value.trim()||"Preview user";$("sideUsername").textContent=$("profileName").textContent;$("profileNotice").textContent="Preview profile updated on this page only.";toast("Preview profile updated.");});
  $("themeSelect").addEventListener("change",e=>{document.body.dataset.theme=e.target.value;toast("Preview appearance updated.");});
  $("settingsLanguage").addEventListener("change",e=>{if(e.target.selectedIndex===1)toast("Persian translation is planned.");});
  $("messagePreviews").addEventListener("change",e=>toast("Message preview preference changed for this demo."));
  $("soundEffects").addEventListener("change",e=>toast("Sound preference changed for this demo."));
})();
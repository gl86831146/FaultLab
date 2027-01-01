import { createApp } from 'vue'
import { createRouter,createWebHashHistory } from 'vue-router'
import App from './App.vue'
import Agent from './Agent.vue'
import Chat from './Chat.vue'
import Home from './Home.vue'
import Library from './Library.vue'
import Tools from './Tools.vue'
import './style.css'

const router=createRouter({
  history:createWebHashHistory(),
  routes:[
    {path:'/',component:Home,meta:{title:'科研工作台'}},
    {path:'/agent',component:Agent,meta:{title:'自主研究 Agent'}},
    {path:'/chat',component:Chat,meta:{title:'智能问答'}},
    {path:'/library',component:Library,meta:{title:'文献检索'}},
    {path:'/tools',component:Tools,meta:{title:'全部工具'}},
    {path:'/:pathMatch(.*)*',redirect:'/'}
  ],
  scrollBehavior:()=>({top:0})
})
router.afterEach(to=>{document.title=to.meta.title+' · FaultLab'})
createApp(App).use(router).mount('#app')

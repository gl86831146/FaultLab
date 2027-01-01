import { createApp } from 'vue'
import { createRouter,createWebHashHistory } from 'vue-router'
import App from './App.vue'
import Personal from './Personal.vue'
import Reports from './Reports.vue'
import Quality from './Quality.vue'
import Signal from './Signal.vue'
import Training from './Training.vue'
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
    {path:'/reports',component:Reports,meta:{title:'实验与报告'}},
    {path:'/quality',component:Quality,meta:{title:'质量评估'}},
    {path:'/personal',component:Personal,meta:{title:'个人空间'}},
    {path:'/signal',component:Signal,meta:{title:'信号处理'}},
    {path:'/training',component:Training,meta:{title:'模型训练'}},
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

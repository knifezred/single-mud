import { createApp } from "vue";
import 'uno.css'
import "./styles/base.css";
import App from "./App.vue";
import { setupStore } from "./store";

async function setupApp() {
  const app = createApp(App);

  setupStore(app);

  app.mount("#app");
}

setupApp();

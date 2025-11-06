import { defineStore } from "pinia";
import { ref } from "vue";
import { getToken, saveToken } from "../../utils/common";

export const useAuthStore = defineStore("app-auth", () => {
  const token = ref(getToken());
  const isLogin = ref(Boolean(token.value));
  const setToken = (newToken: string) => {
    token.value = newToken;
    saveToken(newToken);
    isLogin.value = Boolean(newToken);
  };

  const playerInfo = ref<Game.PlayerInfo>({
    id: 0,
    name: "神秘人",
    sect: "未知",
    hp: 0,
    maxHp: 100,
    mp: 0,
    maxMp: 100,
    exp: 0,
    level: 1,
    money: 0,
    avatar: "/imgs/avatar/default2.png",
  });

  const setPlayerInfo = (newPlayerInfo: Game.PlayerInfo) => {
    playerInfo.value = newPlayerInfo;
  };

  return {
    token,
    isLogin,
    playerInfo,
    setToken,
    setPlayerInfo,
  };
});

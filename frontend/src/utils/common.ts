export const getToken = () => {
  return localStorage.getItem("app-auth-token");
};

export const saveToken = (token: string) => {
  localStorage.setItem("app-auth-token", token || "");
};

export const generateUUID = () => {
  return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
    const r = (Math.random() * 16) | 0;
    const v = c === "x" ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
};

import { createSlice } from "@reduxjs/toolkit";

const authSlice = createSlice({
  name: "auth",
  initialState: {
    organization: null,
    status: "loading",
    submitting: false,
  },
  reducers: {
    fetchMeRequest() {},
    loginRequest(state) {
      state.submitting = true;
    },
    registerRequest(state) {
      state.submitting = true;
    },
    logoutRequest() {},
    authSuccess(state, action) {
      state.organization = action.payload;
      state.status = "authenticated";
      state.submitting = false;
    },
    authAnonymous(state) {
      state.organization = null;
      state.status = "anonymous";
      state.submitting = false;
    },
    authFinished(state) {
      state.submitting = false;
    },
  },
});

export const {
  fetchMeRequest,
  loginRequest,
  registerRequest,
  logoutRequest,
  authSuccess,
  authAnonymous,
  authFinished,
} = authSlice.actions;

export default authSlice.reducer;

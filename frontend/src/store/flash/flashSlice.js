import { createSlice, nanoid } from "@reduxjs/toolkit";

const flashSlice = createSlice({
  name: "flash",
  initialState: { items: [] },
  reducers: {
    showFlash: {
      reducer(state, action) {
        const exists = state.items.some((item) => item.content === action.payload.content && item.type === action.payload.type);
        if (!exists) state.items.push(action.payload);
      },
      prepare({ type = "error", content }) {
        return { payload: { id: nanoid(), type, content } };
      },
    },
    dismissFlash(state, action) {
      state.items = state.items.filter((item) => item.id !== action.payload);
    },
  },
});

export const { showFlash, dismissFlash } = flashSlice.actions;
export default flashSlice.reducer;

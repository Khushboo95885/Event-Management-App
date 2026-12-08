import { createSlice, nanoid } from "@reduxjs/toolkit";

const flashSlice = createSlice({
  name: "flash",
  initialState: { items: [] },
  reducers: {
    showFlash: {
      reducer(state, action) {
        state.items.push(action.payload);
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

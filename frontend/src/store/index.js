import { configureStore } from "@reduxjs/toolkit";
import createSagaMiddleware from "redux-saga";
import { attachStore } from "../api/http";
import authReducer from "./auth/authSlice";
import flashReducer from "./flash/flashSlice";
import rootSaga from "./rootSaga";

const sagaMiddleware = createSagaMiddleware();

export const store = configureStore({
  reducer: {
    auth: authReducer,
    flash: flashReducer,
  },
  middleware: (getDefaultMiddleware) => getDefaultMiddleware({ thunk: false }).concat(sagaMiddleware),
});

sagaMiddleware.run(rootSaga);
attachStore(store);

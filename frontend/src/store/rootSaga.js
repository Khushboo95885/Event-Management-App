import { all, fork } from "redux-saga/effects";
import { authSaga } from "./auth/authSaga";
import { flashSaga } from "./flash/flashSaga";

export default function* rootSaga() {
  yield all([fork(authSaga), fork(flashSaga)]);
}

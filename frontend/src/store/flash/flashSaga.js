import { delay, put, takeEvery } from "redux-saga/effects";
import { dismissFlash, showFlash } from "./flashSlice";

function* hideAfterFiveSeconds(action) {
  yield delay(5000);
  yield put(dismissFlash(action.payload.id));
}

export function* flashSaga() {
  yield takeEvery(showFlash.type, hideAfterFiveSeconds);
}

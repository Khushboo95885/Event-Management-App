import { delay, put, takeEvery } from "redux-saga/effects";
import { dismissFlash, showFlash } from "./flashSlice";

function* dismissAfterThreeSeconds(action) {
  yield delay(3000);
  yield put(dismissFlash(action.payload.id));
}

export function* flashSaga() {
  yield takeEvery(showFlash.type, dismissAfterThreeSeconds);
}

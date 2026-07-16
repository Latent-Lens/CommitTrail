"use strict";

/**
 * Mock FileSystemEntry-style objects for unit-testing app.js's directory
 * scanning logic without a real drag-and-drop payload from the OS (which
 * can't be constructed from JS/CDP). Only loaded by the test harness.
 */
function makeMockDirEntry(name, children = []) {
  let exhausted = false;
  return {
    isDirectory: true,
    isFile: false,
    name,
    createReader() {
      return {
        readEntries(successCallback) {
          if (exhausted) {
            successCallback([]);
            return;
          }
          exhausted = true;
          successCallback(children);
        },
      };
    },
  };
}

function makeMockFileEntry(name) {
  return { isDirectory: false, isFile: true, name };
}

function makeMockDataTransferItem(entry) {
  return { kind: "file", webkitGetAsEntry: () => entry };
}

function makeMockFile(webkitRelativePath) {
  const name = webkitRelativePath.split("/").pop();
  return { name, webkitRelativePath };
}

window.CommitTrailTestUtils = {
  makeMockDirEntry,
  makeMockFileEntry,
  makeMockDataTransferItem,
  makeMockFile,
};

import pandas as pd
from sklearn.model_selection import train_test_split
from imblearn.over_sampling import ADASYN, SMOTE
from imblearn.under_sampling import RandomUnderSampler
import optuna
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression, LinearRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.naive_bayes import GaussianNB
from xgboost import XGBClassifier
from sklearn.metrics import  r2_score, roc_auc_score, accuracy_score, precision_recall_fscore_support
import shap
from sklearn.preprocessing import OneHotEncoder
from optuna.samplers import TPESampler
import numpy as np
from collections import Counter

#setting np random seed to make Hyperparameter tuning reproducible
np.random.seed(10)



def tuning_objective(trial, model_type, param_ranges, X_train, y_train, X_val, y_val):
    #trial: optuna parameter, model_type: ml model, param_ranges: hyperparameter ranges,
    #X_train e y_train: training data, X_val e y_val: validation data

    #adding optuna's command trial.suggest_int(key, range) to param_ranges values
    #or, adding trial.suggest_float(key,range) to param_ranges values
    #or, adding only key = value if does not have range
    params =  {
    key: (
        trial.suggest_int(key, *value_range) if isinstance(value_range, tuple) and all(isinstance(v, int) for v in value_range)
        else trial.suggest_float(key, *value_range) if isinstance(value_range, tuple) and all(isinstance(v, float) for v in value_range)
        else trial.suggest_float(key, *value_range, log=True) if key == 'C'
        else value_range
    )
    for key, value_range in param_ranges.items()
}

    model = model_type(**params)
    model.fit(X_train, y_train)
    y_pred = model.predict_proba(X_val)[:, 1]
    auc = roc_auc_score(y_val, y_pred)
    #optimizing model by roc auc
    return auc
    
  







def train_model(data, na_method, features, target, oversample, optimized, model): 
    #Dataframe: train set, na_method: method to deal with null values,  features: chosen columns,
    #target: target column, oversample: balancing, optimized: dict with values to optimize, 
    # model: ML model in sklearn format like "RandomForestClassifier"

    #loading clean database
    dataframe = data.copy()

    #splitting in train set and test set
    train_set, test_set = train_test_split(dataframe, test_size = 0.3, random_state = 0)
    df = train_set


    #identifying feature type
    numeric_features = df[features].select_dtypes(include=np.number).columns.tolist()
    categorical_features = df[features].select_dtypes(include=['object', 'category']).columns.tolist()
    
    #choosing null values method
    if na_method == 'DNA':
        df = df.dropna(subset=features) # features = ['ST3', 'DFT']
        test_set = test_set.dropna(subset=features) # features = ['ST3', 'TMTba', 'DFT']
    if na_method == 'imputation':
        for Fe in numeric_features:
            df[Fe] = df[Fe].fillna(df[Fe].mean())
            test_set[Fe] = test_set[Fe].fillna(df[Fe].mean())
        for Fe in categorical_features:
            mode_val = df[Fe].mode()[0] # 1. Calcula a moda SOMENTE no treino
            df[Fe] = df[Fe].fillna(mode_val) # 2. Aplica no treino
            test_set[Fe] = test_set[Fe].fillna(mode_val) # 3. Aplica a MESMA moda no teste

    #after treating test_set nas, its not used

    final_numeric_features = numeric_features.copy()

    if categorical_features:
        encoder = OneHotEncoder(handle_unknown='ignore', sparse_output=False, drop='first')
        
        # 1. Aprende COM O TREINO
        encoder.fit(df[categorical_features])
        encoded_cols = encoder.get_feature_names_out(categorical_features)
        
        # 2. Transforma o TREINO (df)
        df_encoded = pd.DataFrame(
            encoder.transform(df[categorical_features]), 
            columns=encoded_cols, 
            index=df.index
        )
        # Lógica mais segura: adiciona novas colunas e remove as antigas
        df = pd.concat([df, df_encoded], axis=1)
        df = df.drop(columns=categorical_features)
        
        # 3. Transforma o TESTE (test_set)
        test_encoded = pd.DataFrame(
            encoder.transform(test_set[categorical_features]), 
            columns=encoded_cols, 
            index=test_set.index
        )
        # Lógica mais segura: adiciona novas colunas e remove as antigas
        test_set = pd.concat([test_set, test_encoded], axis=1)
        test_set = test_set.drop(columns=categorical_features)

        # 4. ATUALIZA a lista final de features
        final_numeric_features.extend(encoded_cols)

    # 5. ATUALIZAR A LISTA DE FEATURES
    # A lista de features agora contém as colunas numéricas e as novas colunas _encoded
    features = final_numeric_features

    #if it's only one feature
    if len(features) == 1:
        X = df[features].values
        pred = X.reshape(-1, 1)
        target_class = df[target]
    else:
        pred = df[features]
        target_class = df[target]

    
    #splitting train set into train + validation
    if optimized:
        X_train, X_val, y_train, y_val = train_test_split(pred, target_class, test_size=0.5, random_state = 0, stratify=target_class)
    else:
        X_train = pred
        y_train = target_class

    print(f"Método: {oversample}. Distribuição de classes ANTES do balanceamento: {Counter(y_train)}")
    #balancing
    if oversample == "SMOTE":
        smote = SMOTE(random_state=0)
        X_train, y_train = smote.fit_resample(X_train, y_train)
    elif oversample == "UNDER":
        under = RandomUnderSampler(random_state=0)
        X_train, y_train = under.fit_resample(X_train, y_train)
    elif oversample == "ADASYN":
        try:
            adasyn = ADASYN(random_state=0)
            X_train, y_train = adasyn.fit_resample(X_train, y_train)
        except (ValueError, RuntimeError) as e:
            print(f"[WARNING] ADASYN failed: {e}. Using data without oversample.")
            # Keep original data
            pass
    print(f"Método: {oversample}. Distribuição de classes DEPOIS do balanceamento: {Counter(y_train)}")
    #optimizing hyperparameters
    if optimized: 
        sampler = TPESampler(seed=10)
        study = optuna.create_study(sampler=sampler, direction='maximize')
        study.optimize(lambda trial: tuning_objective(trial, model_type=model, param_ranges=optimized, X_train=X_train, y_train=y_train, X_val=X_val, y_val=y_val ), n_trials=30, n_jobs=-1)
        #store best params
        besthp = study.best_params
        #store static params in a different dict
        fixed_params = {key: value for key, value in optimized.items() if not isinstance(value, (tuple, list))}
        besthp.update(fixed_params) #update dict with all params

    
    #creating and training the model
        trained_model = model(**besthp)
        trained_model = trained_model.fit(X_train, y_train)
        return trained_model, test_set, besthp, features
    else: #if optimized is False
        trained_model = model()
        trained_model = trained_model.fit(X_train, y_train)
        return trained_model, test_set, features
        

    


def evaluator(model, test_set, features, target):
    X_test = test_set[features]
    y_test = test_set[target]
    y_pred = model.predict(X_test)

    a = round(accuracy_score(y_test, y_pred)*100)
    p, r, f, s = precision_recall_fscore_support(y_test, y_pred)
    p = round(p[1]*100)
    r = round(r[1]*100)
    f = round(f[1]*100)
    #  ROC and AUC


    y_pred_proba = model.predict_proba(X_test)[:, 1]
    auc = round(roc_auc_score(y_test, y_pred_proba)*100)
    return a, p, r, f, auc



#function to run several combinations of models and return a dataframe with the results
def build_models(dataframe, modelc, predictors,targ, na, over, hps):
    df = dataframe.copy()
    results = pd.DataFrame(columns=['Model','NA Method','Features','Oversampling','Hyperparameters', 'Accuracy', 'Precision','Recall','F1','AUC'])
    for model in modelc:
        for pred in predictors:
            for nam in na: 
                for os in over: 
                    if hps:
                        for key, valuehp in hps.items():
                            if model == key:
                                trained_model, test, bhp, ff = train_model(data=df,na_method=nam,features=pred,target=targ,oversample=os,optimized=valuehp, model=model)
                                a, p, r, f, auc = evaluator(model=trained_model, test_set=test, features=ff, target=targ)
                                newrow = {'Model':model, 'NA Method':nam, 'Features':pred, 'Oversampling':os, 'Hyperparameters':bhp, 'Accuracy': a, 'Precision': p, 'Recall': r, 'F1':f, 'AUC': auc}
                                results = results._append(newrow, ignore_index=True)
                    else:
                        trained_model, test, ff= train_model(data=df,na_method=nam,features=pred,target=targ,oversample=os,optimized=False, model=model)
                        a, p, r, f, auc = evaluator(model=trained_model, test_set=test, features=ff, target=targ)
                        newrow = {'Model':model, 'NA Method':nam, 'Features':pred, 'Oversampling':os, 'Hyperparameters':'None', 'Accuracy': a, 'Precision': p, 'Recall': r, 'F1':f, 'AUC': auc}
                        results = results._append(newrow, ignore_index=True)
    cols_to_convert = ['Accuracy', 'Precision', 'Recall', 'F1', 'AUC']
    results[cols_to_convert] = results[cols_to_convert].astype(int)
    #Generalizar: separar colunas com listas e transformar tudo em string ou numero
    results['Model'] = results['Model'].apply(lambda x: x.__name__ if isinstance(x, type) else str(x))
    results['Features'] = results['Features'].apply(lambda x: ','.join(x) if isinstance(x, list) else str(x))
    results['Oversampling'] = results['Oversampling'].apply(lambda x: str(x))
    return results




#function to create a regression for SHAP use
def posthoc_regression(dataframe, regression, target, selected_columns):
    #dataframe obtained from build_models
    #regression = chosen regression (RandomForest or LinearRegression)
    df = dataframe.copy()

    Xv = df[selected_columns].copy()
    Xv = Xv.drop('Hyperparameters', axis=1, errors='ignore')
    y = df[target]
    encoder = OneHotEncoder(sparse_output=False)
    Xenc = encoder.fit_transform(Xv)
    feature_names = encoder.get_feature_names_out(Xv.columns)
    Xenc_df = pd.DataFrame(Xenc, columns=feature_names, index=df.index)
    if regression == LinearRegression:
      fit_model = regression().fit(Xenc_df, y)
    else:
      fit_model = regression(random_state=0).fit(Xenc_df, y)
    y_pred = fit_model.predict(Xenc_df)
    r2 = r2_score(y, y_pred)
    return fit_model, Xenc_df, r2


#function to use SHAP functions
def doshap(regressionmodel, X):
  #regressionmodel = trained model obtained from posthoc
  #X = Encoded X obtained from posthoc
  if regressionmodel == RandomForestRegressor(): #Trocar para deteccao com modelo baseado em arvore ou algo do tipo
    explainer = shap.TreeExplainer(regressionmodel, X)
  else:
    explainer = shap.Explainer(regressionmodel, X)
  shap_values = explainer(X)
  return shap_values


def get_best_params(df, X, shapval, selected_columns):
  #df is dataframe with results from build_models 
  #X is dataframe returned from posthoc_regression
  #selected_columns: list with the columns selected for analysis
    feature_names = X.columns
    # convert shap val to df
    df = df.copy()
    shap_df = pd.DataFrame(shapval.values, columns=feature_names)
    merged_df = pd.concat([df.reset_index(drop=True), shap_df.reset_index(drop=True)], axis=1)
    Xf = df[selected_columns].copy()
    Xf = Xf.drop('Hyperparameters', axis=1, errors='ignore')
    results = pd.DataFrame()
    for col in Xf.columns:
      for val in Xf[col].unique():
        label = f'Is_{val}'
        merged_df[label] = merged_df[col].apply(lambda x: x == val)
        merged_df1 = merged_df.select_dtypes(exclude=['object'])
        groupedlr = merged_df1.groupby(label).mean()
        label_col = f"{col}_{val}"
        columns_selected = groupedlr[[label_col]]
        results = results._append(columns_selected)
    true_values = results.loc[True]


    # create dict with best params
    max_values = {}
    for col in selected_columns:
        shap_cols = [c for c in true_values.columns if c.startswith(col + "_")]
        if shap_cols:
            best_col = true_values[shap_cols].max().idxmax()
            best_val = best_col.split("_", 1)[-1]
            max_values[col] = best_val
    return pd.DataFrame([max_values])

        

from collections import namedtuple

_RegressiveMultivariateModelSelection = namedtuple("RegressiveMultivariateModelSelection", ["shap_values", "recommended_dataframe"])

class RegressiveMultivariateModelSelection(_RegressiveMultivariateModelSelection):
    __slots__ = () 
    def __repr__(self):
        return f"{self.__class__.__name__}(shap_values={self.shap_values}, recommended_dataframe={self.recommended_dataframe})"


def RMMS(dataframe, regressionAlg, target, selected_columns):
    #dataframe is dataframe with results from build_models
    #regressionAlg is chosen regression (RandomForest or LinearRegression)
    #target is target
    df = dataframe.copy()
    df[selected_columns] = df[selected_columns].astype(str)
    model, x, r2 = posthoc_regression(df, regressionAlg, target, selected_columns)
    print('R2 - shap power of explicability: ', r2)
    shap_values = doshap(model, x)
    shap.plots.beeswarm(shap_values, max_display=20)
    params = get_best_params(df, x, shap_values, selected_columns)
    df[selected_columns] = df[selected_columns].astype(str)
    params[selected_columns] = params[selected_columns].astype(str)

    merged_df = pd.merge(df, params, on=selected_columns, how='inner')
    df_sorted = df.sort_values(by=target, ascending=False)
    top_row = df_sorted.head(1)
    final_df = pd.concat([merged_df, top_row], axis=0, ignore_index=True)
    final_df.index = final_df.index.map({0: 'Recommended', 1: 'Max Value'})
    return RegressiveMultivariateModelSelection(shap_values=shap_values, recommended_dataframe=final_df)
